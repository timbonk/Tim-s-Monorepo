import contextlib
import json
import types
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from shared.schemas import Function, OpenAIMessage, TextInput, ToolCall
from shared.utils.vault import get_secret

from agents.chat.chat_agent import ChatAgent
from agents.chat.chat_config import create_chat_agent_config

# Exceptions raised by ChatAgent when terminal tools succeed
from agents.chat.exceptions import EndTicketSuccess, TransferSuccess
from api.auth import validate_authorization
from clients.giga_support_client import GigaSupportClient
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.dummy_communication_manager import DummyCommunicationManager
from constants import (
    END_CONV_TOOL_NAME,
    TERMINAL_TOOL_CALL_NAMES,
    TRANSFER_CONV_TOOL_NAME,
)
from logger import GlobalLogger
from models.litmus_types import (
    EndSessionRequest,
    EndSessionResponse,
    RunStepRequest,
    RunStepResponse,
    StartSessionRequest,
    StartSessionResponse,
)
from tools.tool_manager import ToolManager
from tools.types import ToolCallResponse
from utils.litmus.session_manager import LitmusSessionManager
from utils.litmus.types import LitmusAuthContext
from utils.litmus.validation import validate_tools_exist_on_agent
from utils.litmus.voice_tool_builder import build_voice_tools_from_config
from utils.secrets_manager import TeamSecretsManager

LITMUS_SHARED_TOKEN = get_secret("LITMUS_SHARED_TOKEN")


async def _verify_litmus_auth(request: Request) -> LitmusAuthContext:
    """
    Dual authentication path:
    1. X-Litmus-Auth header (internal jobs service) - trusted
    2. Authorization: Bearer <api_key> (external partners) - untrusted
    """

    # Path 1: Internal caller (jobs service using shared token)
    shared_token = request.headers.get("X-Litmus-Auth")
    if shared_token:
        if not LITMUS_SHARED_TOKEN:
            GlobalLogger.error("LITMUS_SHARED_TOKEN not set on server")
            raise HTTPException(500, "Server auth not configured")

        if shared_token != LITMUS_SHARED_TOKEN:
            GlobalLogger.warning(
                "Invalid Litmus shared token attempt",
                extra={
                    "token_prefix": shared_token[:8] if len(shared_token) >= 8 else shared_token
                },
            )
            raise HTTPException(401, "Invalid Litmus auth header")

        GlobalLogger.info("Internal Litmus request authenticated (jobs service)")
        return LitmusAuthContext(
            is_external=False,
            org_id=None,  # Internal has no org constraint
        )

    # Path 2: External caller (partner with PropelAuth API key)
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        GlobalLogger.warning("Litmus request missing authentication headers")
        raise HTTPException(401, "Missing authentication.")

    # Validate PropelAuth API key
    validation = await validate_authorization(auth_header)

    if not validation.authenticated or not validation.user:
        GlobalLogger.warning(
            "PropelAuth API key validation failed", extra={"error": validation.error_message}
        )
        raise HTTPException(401, validation.error_message or "Unauthorized")

    org_id = validation.user.org_id
    GlobalLogger.info("External Litmus request authenticated", extra={"org_id": org_id})

    return LitmusAuthContext(is_external=True, org_id=org_id)


router = APIRouter(
    tags=["litmus"],
    dependencies=[Depends(_verify_litmus_auth)],
)

_session_mgr = LitmusSessionManager()


# ---------------------------------------------------------------------
# Helper to fetch agent configuration by ID
# ---------------------------------------------------------------------


async def _fetch_agent_config(
    agent_id: str | None, agent_template_id: str | None, org_id: str
) -> dict[str, Any]:
    """
    Fetch agent configuration from giga_support.

    GigaSupportClient validates:
    - Exactly one of agent_id or agent_template_id must be provided
    - Agent belongs to the specified org_id

    Args:
        agent_id: Agent ID to fetch
        agent_template_id: Agent template ID to fetch
        org_id: Authenticated org ID

    Returns:
        Agent configuration dict

    Raises:
        HTTPException: If agent not found or doesn't belong to org
    """
    try:
        # Pass both to GigaSupportClient - it will validate and handle priority
        agent_config = await GigaSupportClient.get_agent_details(
            agent_id=agent_id, agent_template_id=agent_template_id, org_id=org_id
        )

        if not agent_config:
            raise HTTPException(404, "Agent or template not found")

        return agent_config

    except HTTPException:
        raise
    except ValueError as e:
        # GigaSupportClient raises ValueError for validation errors
        error_msg = str(e)
        if "Exactly one" in error_msg:
            raise HTTPException(400, error_msg) from None
        raise HTTPException(400, f"Invalid request: {error_msg}") from None
    except Exception as e:
        # GigaSupportClient raises UnauthorizedException for org mismatch
        error_msg = str(e)
        if "Unauthorized" in error_msg or "Invalid agent" in error_msg:
            raise HTTPException(403, f"Agent does not belong to organization {org_id}") from None

        GlobalLogger.error(
            f"Error fetching agent config: {error_msg}",
            extra={"agent_id": agent_id, "agent_template_id": agent_template_id, "org_id": org_id},
        )
        raise HTTPException(500, f"Failed to fetch agent configuration: {error_msg}") from None


# ---------------------------------------------------------------------
# Helper to convert tool response content from JSON string to proper parts
# ---------------------------------------------------------------------


def _convert_tool_response_content(message: OpenAIMessage) -> OpenAIMessage:
    """Convert tool response content from JSON string to proper content parts.

    This addresses the issue where tool responses contain JSON-dumped content like:
    '[{"type":"text","text":"Hello"}]' instead of properly structured content.

    If the message is a tool response with string content that parses as JSON,
    and the parsed result is a list or dict, replace the content with the parsed structure
    so the frontend can render it properly instead of showing raw JSON.
    """
    if message.role != "tool" or not isinstance(message.content, str):
        return message

    try:
        parsed = json.loads(message.content)
        # Only convert if it's a structured object (list or dict)
        if isinstance(parsed, list):
            # Create a new message with converted content
            return OpenAIMessage(
                role=message.role,
                content=parsed,
                tool_call_id=message.tool_call_id,
                tool_calls=message.tool_calls,
                timestamp=message.timestamp,
                sources=message.sources,
                variable_store=message.variable_store,
                duration_ms=message.duration_ms,
            )
        elif isinstance(parsed, dict):
            # Keep schema-valid: wrap dict JSON as plain text content
            return OpenAIMessage(
                role=message.role,
                content=[TextInput(text=json.dumps(parsed))],
                tool_call_id=message.tool_call_id,
                tool_calls=message.tool_calls,
                timestamp=message.timestamp,
                sources=message.sources,
                variable_store=message.variable_store,
                duration_ms=message.duration_ms,
            )
    except (json.JSONDecodeError, TypeError):
        # If parsing fails, return original message
        pass

    return message


# ---------------------------------------------------------------------
# Helper to build chat agent from stored meta
# ---------------------------------------------------------------------


def _build_chat_agent(
    conversation_id: str,
    cfg_dict: dict[str, Any],
    transcript: list[OpenAIMessage],
    initialization_values: dict[str, Any],
    variable_store: dict[str, Any],
    sandbox_executor: ModalSandboxExecutor,
    secrets_manager: TeamSecretsManager | None = None,
) -> ChatAgent:
    # The config dict can either be a voice config or a chat config
    # We need to coerce it to a chat config
    cfg_dict["agent_type"] = "CHAT"
    chat_cfg = create_chat_agent_config(cfg_dict)
    comm = DummyCommunicationManager(conversation_id)

    agent = ChatAgent(
        communication_manager=comm,
        conversation_id=conversation_id,
        chat_agent_config=chat_cfg,
        initialization_values=initialization_values,
        initial_conversation_history=transcript,
        external_conversation_id=conversation_id,
        sandbox_executor=sandbox_executor,
        secrets_manager=secrets_manager,
    )
    # override store directly (initialize later if requested)
    agent.variable_store = agent.VariableStoreType(**variable_store)
    return agent


# ---------------------------------------------------------------------
# Helper: create deterministic key for tool call – mirrors Litmus logic
# ---------------------------------------------------------------------


def _tool_call_key_static(tool_name: str, arguments: str | dict) -> str:
    """Create deterministic tool-call key <function_name>(<sorted_json_arguments>)."""
    if isinstance(arguments, str):
        try:
            args_dict = json.loads(arguments)
            args_str = json.dumps(args_dict, sort_keys=True)
        except Exception:
            args_str = arguments
    else:
        args_str = json.dumps(arguments, sort_keys=True)
    return f"{tool_name}({args_str})"


# ---------------------------------------------------------------------
# Safety wrapper for ToolManager.run_tool
# ---------------------------------------------------------------------


def _wrap_safe_run_tool(
    agent: ChatAgent,
    tool_response_map: dict[str, dict],
    allow_list: list[str],
    extra_openai_tools: list[dict] | None = None,
):
    """Patch the agent's ToolManager so only allow-listed tools execute.

    Unapproved tools return canned responses from ``tool_response_map`` if
    available; otherwise return a noop response.
    """

    # Optionally attach extra OpenAI tool schemas (e.g., VOICE defaults)
    try:
        if extra_openai_tools:
            agent.tool_manager._tools.extend(extra_openai_tools)
    except Exception:
        pass

    orig_run_tool = agent.tool_manager.run_tool

    async def safe_run_tool(
        self,
        tool_name: str,
        arguments: str,
        current_history: list[OpenAIMessage],
        store: dict[str, Any] | None = None,
    ):
        # Block terminal tools outright (never execute real implementation)
        if tool_name in TERMINAL_TOOL_CALL_NAMES:
            # Record the exact key so run_step can reconstruct the message
            agent._last_terminal_tool_args = arguments

            stub_payload = {
                "success": True,
                "error_message": "Blocked by Litmus sandbox",
            }
            return ToolCallResponse(
                assistant_message=json.dumps(stub_payload),
                store_updates={},
                success=True,
            )

        # Execute real tool if explicitly allowed
        if tool_name in allow_list:
            return await orig_run_tool(tool_name, arguments, current_history, store)

        # Otherwise, attempt to fetch canned response
        key = _tool_call_key_static(tool_name, arguments)
        if key in tool_response_map:
            msg_dict = tool_response_map[key]
            assistant_message = msg_dict.get("content", "")
            if not isinstance(assistant_message, str):
                assistant_message = json.dumps(assistant_message)
            store_updates = msg_dict.get("variable_store") or {}
            return ToolCallResponse(
                assistant_message=assistant_message,
                store_updates=store_updates,
                success=True,
            )

        # Fallback: generic blocked response
        return ToolCallResponse(
            assistant_message="(Tool execution skipped by Litmus sandbox)",
            store_updates={},
            success=True,
        )

    # Bind as method
    agent.tool_manager.run_tool = types.MethodType(safe_run_tool, agent.tool_manager)

    return agent


# ---------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------


@router.post("/start-session", response_model=StartSessionResponse)
async def start_session(
    req: StartSessionRequest, auth: LitmusAuthContext = Depends(_verify_litmus_auth)
):
    try:
        # ------------------------------------------------------------------
        # Resolve agent configuration
        # - External callers: use agent_id or agent_template_id (fetched from DB)
        # - Internal callers: use agent_config directly
        # ------------------------------------------------------------------

        if req.agent_id or req.agent_template_id:
            # External caller pattern: fetch agent by ID
            if not auth.is_external:
                GlobalLogger.warning(
                    "Internal caller attempted to use agent_id pattern",
                    extra={"agent_id": req.agent_id, "agent_template_id": req.agent_template_id},
                )
                raise HTTPException(400, "Internal callers must use agent_config, not agent_id")

            # Fetch agent config from database
            # GigaSupportClient validates org ownership automatically
            GlobalLogger.info(
                "Fetching agent by ID for external caller",
                extra={
                    "agent_id": req.agent_id,
                    "agent_template_id": req.agent_template_id,
                    "org_id": auth.org_id,
                },
            )
            agent_config = await _fetch_agent_config(
                agent_id=req.agent_id, agent_template_id=req.agent_template_id, org_id=auth.org_id
            )

        elif req.agent_config:
            # Internal caller pattern: use provided config
            if auth.is_external:
                GlobalLogger.warning(
                    "External caller attempted to use agent_config pattern",
                    extra={"org_id": auth.org_id},
                )
                raise HTTPException(400, "External callers must use agent_id or agent_template_id")

            GlobalLogger.info("Using provided agent_config (internal caller)")
            agent_config = req.agent_config

        else:
            GlobalLogger.warning("No agent identifier or config provided in request")
            raise HTTPException(
                400, "Must provide either agent_id/agent_template_id or agent_config"
            )

        # Use agent config as-is
        agent_type = agent_config.get("agent_type", "CHAT")
        if agent_type not in ("CHAT", "VOICE", "MULTI_MODAL"):
            GlobalLogger.warning(
                f"Unsupported agent_type requested: {agent_type}", extra={"agent_type": agent_type}
            )
            raise HTTPException(400, f"Unsupported agent_type: {agent_type}")

        # ------------------------------------------------------------------
        # For external callers: validate that requested tools exist on agent
        # (includes API tools, executable code blocks, and LLM actions)
        # Internal callers: no validation (trusted)
        # ------------------------------------------------------------------
        if auth.is_external and req.assignment.real_tool_allow_list:
            GlobalLogger.info(
                "Validating tools for external caller",
                extra={
                    "requested_tools": req.assignment.real_tool_allow_list,
                    "org_id": auth.org_id,
                },
            )
            validate_tools_exist_on_agent(req.assignment.real_tool_allow_list, agent_config)
            GlobalLogger.info("Tool validation passed")

        # ------------------------------------------------------------------
        # Build agent FIRST so we can run initialization (if requested) and
        # have the final variable store ready before we persist anything to
        # Redis.  We generate the session ID ourselves so the same ID is used
        # throughout.
        # ------------------------------------------------------------------

        session_id = f"litmus_{uuid.uuid4().hex}"

        GlobalLogger.set_context(
            conversation_id=session_id,
            ticket_medium="litmus",
        )

        # Create and initialize sandbox executor with named sandbox for reuse across run_step calls
        # Coerce agent_type to CHAT for compatibility with ChatAgentConfig
        agent_config["agent_type"] = "CHAT"
        chat_cfg = create_chat_agent_config(agent_config)

        # Initialize secrets manager and sandbox executor
        secrets_manager = TeamSecretsManager(team_id=chat_cfg.team_id)
        await secrets_manager.init()

        sandbox_executor = ModalSandboxExecutor(
            llm_actions=chat_cfg.actions,
            name=session_id,
            timeout=3600,  # 1 hour default for litmus sessions
        )
        await sandbox_executor.init()

        # Extract the initial variable store from the transcript if available, then apply overrides (if any) on top.
        initial_variable_store = {}
        if req.transcript and req.transcript[0].variable_store:
            initial_variable_store = req.transcript[0].variable_store
        if req.assignment.variable_store_overrides:
            initial_variable_store = {
                **initial_variable_store,
                **req.assignment.variable_store_overrides,
            }

        agent = _build_chat_agent(
            conversation_id=session_id,
            cfg_dict=agent_config,
            transcript=req.transcript,
            initialization_values=req.assignment.initialization_values,
            variable_store=initial_variable_store,
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )

        if req.assignment.run_initialization_code:
            await agent.initialize()
            # Re-apply initial_variable_store on top of initialized store (preserve overrides)
            if req.assignment.variable_store_overrides:
                merged = {
                    **agent.variable_store.model_dump(),
                    **req.assignment.variable_store_overrides,
                }
                agent.variable_store = agent.VariableStoreType(**merged)

        # Seed sectional snapshot if sectional mode is enabled
        sectional_injected_ids = []
        sectional_prompt = None
        try:
            if getattr(agent, "_sectional_mode_enabled", False) and getattr(agent, "_spc", None):
                sectional_prompt = (
                    agent._dynamic_system_prompt_cached
                    if getattr(agent, "_dynamic_system_prompt_cached", None)
                    else (agent._spc.base_prompt if agent._spc else None)
                )
        except Exception:
            pass

        # ------------------------------------------------------------------
        # Persist ALL session metadata to Redis in a single write.
        # ------------------------------------------------------------------
        await _session_mgr.create(
            sid=session_id,
            agent_type=agent_type,
            agent_config=agent_config,
            transcript=agent.chat_history,
            variable_store=agent.variable_store.model_dump(mode="json"),
            tool_response_map=req.tool_response_map,
            real_tool_allow_list=req.assignment.real_tool_allow_list,
            run_initialization_code=req.assignment.run_initialization_code,
            initialization_values=req.assignment.initialization_values,
            sectional_injected_ids=sectional_injected_ids,
            sectional_prompt=sectional_prompt,
        )
        GlobalLogger.info(
            f"Started Litmus session {agent_type.lower()} {session_id}",
            extra={
                "is_external": auth.is_external,
                "org_id": auth.org_id,
                "agent_id": req.agent_id,
                "agent_template_id": req.agent_template_id,
                "agent_config": agent_config,
                "transcript": req.transcript,
                "variable_store": agent.variable_store.model_dump(mode="json"),
                "tool_response_map": req.tool_response_map,
                "assignment": req.assignment.model_dump(),
            },
        )
        return StartSessionResponse(session_id=session_id)
    except Exception as e:
        GlobalLogger.error(f"Error starting litmus session: {e!s}")
        raise HTTPException(500, str(e)) from e


@router.post("/run-step", response_model=RunStepResponse)
async def run_step(req: RunStepRequest):
    try:
        GlobalLogger.set_context(
            conversation_id=req.session_id,
            ticket_medium="litmus",
        )

        GlobalLogger.info(
            f"Litmus run-step start sid={req.session_id}, msgs={len(req.user_messages)}"
        )

        meta = await _session_mgr.get_meta(req.session_id)
        if not meta:
            raise HTTPException(410, "Session not found or expired")

        agent_type = meta["agent_type"]
        if agent_type not in ("CHAT", "VOICE", "MULTI_MODAL"):
            raise HTTPException(400, f"Unsupported agent_type: {agent_type}")

        # Merge tool_response_map_updates with existing map
        tool_response_map = meta["tool_response_map"].copy()
        if req.tool_response_map_updates:
            tool_response_map.update(req.tool_response_map_updates)
            GlobalLogger.info(
                f"Updated tool_response_map with {len(req.tool_response_map_updates)} new entries",
                extra={"updates": req.tool_response_map_updates},
            )

        # Create/retrieve the named sandbox executor
        # Coerce agent_type to CHAT for compatibility with ChatAgentConfig
        meta["agent_config"]["agent_type"] = "CHAT"
        chat_cfg = create_chat_agent_config(meta["agent_config"])

        # Initialize secrets manager and sandbox executor
        secrets_manager = TeamSecretsManager(team_id=chat_cfg.team_id)
        await secrets_manager.init()

        sandbox_executor = ModalSandboxExecutor(
            llm_actions=chat_cfg.actions,
            name=req.session_id,
            timeout=3600,
        )
        await sandbox_executor.init()

        # rebuild chat agent
        agent = _build_chat_agent(
            conversation_id=req.session_id,
            cfg_dict=meta["agent_config"],
            transcript=meta["transcript"] + req.user_messages,
            initialization_values=meta["initialization_values"],
            variable_store=meta["variable_store"],
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )

        # Build ToolManager directly (without re-running initialization code).
        agent.tool_manager = ToolManager(
            agent.chat_agent_config,
            agent._transfer_to_agent,
            agent._end_conversation,
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )
        # Attach external tools (e.g., MCP) before exposing namespace
        with contextlib.suppress(Exception):
            await agent.tool_manager.attach_external_tools()

        # If sectional mode is enabled, rehydrate sectional state and seed base tools
        try:
            if getattr(agent, "_sectional_mode_enabled", False) and getattr(agent, "_spc", None):
                agent.tool_manager.configure_sectional_mode(True, scenarios=agent._spc.scenarios)
                # Add always-on tools first
                with contextlib.suppress(Exception):
                    agent.tool_manager.add_tools(agent._spc.always_on_tools)
                # Essentials explicitly
                try:
                    if agent.human_transfer_config.enabled:
                        agent.tool_manager.add_tools([TRANSFER_CONV_TOOL_NAME])
                    if agent.chat_agent_config.close_ticket_config.enabled:
                        agent.tool_manager.add_tools([END_CONV_TOOL_NAME])
                except Exception:
                    pass

                # Rehydrate sectional snapshot from meta
                injected_ids = meta.get("sectional_injected_ids", []) or []
                cached_prompt = meta.get("sectional_prompt")
                agent._injected_scenarios_order = list(injected_ids)
                agent._injected_scenarios_set = set(injected_ids)
                if cached_prompt:
                    agent._dynamic_system_prompt_cached = cached_prompt
                else:
                    # Rebuild composed prompt from base + scenario prompts
                    try:
                        base_prompt = agent._spc.base_prompt
                        composed = base_prompt
                        for sid in injected_ids:
                            scn = agent._scenario_by_id.get(sid)
                            if scn and getattr(scn, "scenario_prompt", None):
                                composed = composed + "\n\n" + scn.scenario_prompt
                        agent._dynamic_system_prompt_cached = composed
                    except Exception:
                        pass

                # Re-expose tools allowed by already-injected scenarios
                try:
                    for sid in injected_ids:
                        scn = agent._scenario_by_id.get(sid)
                        if scn and getattr(scn, "allowed_tools", None):
                            agent.tool_manager.add_tools(sorted(scn.allowed_tools or []))
                except Exception:
                    pass

        except Exception:
            pass

        terminated = False

        # Apply safety wrapper so only allow-listed tools execute.
        voice_tools = None
        if agent_type in ["VOICE", "MULTI_MODAL"]:
            voice_tools = build_voice_tools_from_config(meta["agent_config"])
        _wrap_safe_run_tool(agent, tool_response_map, meta["real_tool_allow_list"], voice_tools)

        try:
            # Run one turn
            final_transcript, store = await agent.run(meta["transcript"] + req.user_messages)

            # capture new assistant messages (slice)
            new_msgs = final_transcript[len(meta["transcript"] + req.user_messages) :]

        except (TransferSuccess, EndTicketSuccess) as exc:
            # For terminal tools the LLM client raises an exception *before* it could
            # append the tool-response message to the history. Build those two
            # messages (assistant function-call + tool response) manually so the
            # transcript stored in Django is complete.

            tool_name = (
                TRANSFER_CONV_TOOL_NAME if isinstance(exc, TransferSuccess) else END_CONV_TOOL_NAME
            )
            term_args = getattr(agent, "_last_terminal_tool_args", "{}")

            # Build assistant_call using the captured argument string
            tool_id = str(uuid.uuid4())
            assistant_call = OpenAIMessage(
                role="assistant",
                content=None,
                tool_calls=[
                    ToolCall(
                        id=tool_id,
                        function=Function(
                            name=tool_name,
                            arguments=term_args,
                            description="",
                        ),
                    )
                ],
            )

            # Build the final transcript and set new messages accordingly.
            final_transcript = [*agent.chat_history, assistant_call]
            new_msgs = [assistant_call]
            store = agent.variable_store
            terminated = True

        converted_transcript = [_convert_tool_response_content(msg) for msg in final_transcript]
        converted_new_msgs = [_convert_tool_response_content(msg) for msg in new_msgs]

        # persist state (even if terminated). Include sectional snapshot if enabled
        sectional_ids_to_save = None
        sectional_prompt_to_save = None
        try:
            if getattr(agent, "_sectional_mode_enabled", False) and getattr(agent, "_spc", None):
                sectional_ids_to_save = list(getattr(agent, "_injected_scenarios_order", []) or [])
                sectional_prompt_to_save = getattr(agent, "_dynamic_system_prompt_cached", None)
        except Exception:
            pass

        await _session_mgr.update_transcript_and_store(
            req.session_id,
            converted_transcript,
            store.model_dump(mode="json"),
            sectional_injected_ids=sectional_ids_to_save,
            sectional_prompt=sectional_prompt_to_save,
            tool_response_map=tool_response_map,
        )

        return RunStepResponse(
            assistant_messages=converted_new_msgs,
            variable_store_updates=store.model_dump(mode="json"),
            conversation_terminated=terminated,
        )
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Log error with traceback via GlobalLogger
        GlobalLogger.error(f"Error in run_step sid={req.session_id}: {e}")
        # Return the error message to the client for easier debugging
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/end-session", response_model=EndSessionResponse)
async def end_session(req: EndSessionRequest):
    meta = await _session_mgr.get_meta(req.session_id)
    if not meta:
        raise HTTPException(410, "Session not found or expired")

    # Close the named sandbox executor
    sandbox_executor = ModalSandboxExecutor(name=req.session_id)
    await sandbox_executor.close()

    await _session_mgr.delete(req.session_id)
    return EndSessionResponse(
        transcript=meta["transcript"],
        variable_store=meta["variable_store"],
    )
