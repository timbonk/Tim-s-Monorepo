import asyncio
import re
from logging import getLogger
from typing import List, Optional

from shared.schemas import OpenAIMessage

from agent_policies.policy_models import (
    AgentPolicyType,
    AgentType,
    BlockNote,
    ExecutableCode,
    LLMActionModel,
    ScenarioSection,
    SystemPromptConfig,
    TransferReason,
)
from agent_policies.prompts.policy_user_prompt import POLICY_USER_MESSAGE
from agent_policies.prompts.sectional_prompt import (
    BASE_PROMPT,
    SCENARIO_PROMPT_TEMPLATE,
    SCENARIO_SUMMARY_TEMPLATE,
)
from agent_policies.prompts.voice_response_guidelines import (
    VOICE_RESPONSE_GUIDELINES,
    VOICE_RESPONSE_SEPARATOR,
)
from clients.litellm import LiteLLMClient
from constants import TRANSFER_CONVERSATION_TOOL_CALL_NAME

logger = getLogger(__name__)

# Strip single backticks around Jinja2 variables: `{{ var }}` → {{ var }}
# Does NOT affect tool names like `tool_name()` since they don't contain {{ }}
_BACKTICK_JINJA_PATTERN = re.compile(r"`(\{\{\s*\w+\s*\}\})`")


def _strip_jinja_backticks(text: str) -> str:
    """Remove backticks wrapping Jinja2 variables (LLM often adds them despite instructions)."""
    return _BACKTICK_JINJA_PATTERN.sub(r"\1", text)


def _format_scenario_static(name: str, content: str) -> str:
    """Format scenario content statically (without LLM rewriting). Used when static_prompt=True or as a fallback on errors."""
    return f"# Scenario: {name}\n\n{content}"


class SectionalPromptService:
    """Build sectional system prompt config (base + scenarios + tools)."""

    @staticmethod
    async def generate_system_prompt_config(
        policy: AgentPolicyType,
        agent_actions: List[LLMActionModel],
        executable_code_blocks: List[ExecutableCode] = [],
        transfer_reasons: Optional[List[TransferReason]] = None,
        org_name: Optional[str] = None,
        agent_type: Optional[AgentType] = None,
        enabled: bool = False,
    ) -> SystemPromptConfig:
        # When sectional config is enabled, use static prompts (no LLM rewriting)
        static_prompt = enabled

        # 1) Build base content (exclude scenarios)
        base_content: str = SectionalPromptService._build_base_content(
            policy=policy, transfer_reasons=transfer_reasons
        )

        # 2) Start building base prompt immediately (no dependency on scenarios)
        base_prompt_task = asyncio.create_task(
            SectionalPromptService._generate_base_prompt(
                base_content=base_content,
                agent_type=agent_type,
                org_name=org_name,
                static_prompt=static_prompt,
            )
        )

        # 3) Build scenario sections (and their summaries) in parallel
        scenarios: List[ScenarioSection] = []

        # Concurrency cap (optional): simple gather for now
        built = await asyncio.gather(
            *(SectionalPromptService._build_single_scenario(scn, agent_actions, executable_code_blocks, static_prompt=static_prompt) for scn in policy.scenarios), return_exceptions=True
        )
        for item in built:
            if isinstance(item, Exception):
                logger.error(f"Scenario build error: {item}")
                continue
            if item is not None:
                scenarios.append(item)

        # Generate base prompt (non-scenario content only; summaries are NOT appended)
        base_prompt: str = await base_prompt_task

        # 4) Extract always-on tools deterministically from the original base content
        #    (avoid LLM-induced formatting in base_prompt).
        always_on_tools: List[str] = await SectionalPromptService._extract_tools(
            text=base_content,
            agent_actions=agent_actions,
            executable_code_blocks=executable_code_blocks,
        )

        return SystemPromptConfig(
            enabled=enabled,
            base_prompt=base_prompt,
            always_on_tools=always_on_tools,
            scenarios=scenarios,
        )

    @staticmethod
    async def _build_single_scenario(
        scn: BlockNote,
        agent_actions: List[LLMActionModel],
        executable_code_blocks: List[ExecutableCode],
        verify_tool_membership: bool = True,
        static_prompt: bool = False,
    ) -> ScenarioSection | None:
        """
        Build a single scenario section with summary, formatted prompt, and tool extraction.
        Extracted as a static method for reuse in shared policy publishing.
        """
        try:
            if not getattr(scn, "markdown", None):
                return None
            summary_task = asyncio.create_task(
                SectionalPromptService._generate_scenario_summary(
                    name=scn.name, content=scn.markdown
                )
            )
            chunk_task = asyncio.create_task(
                SectionalPromptService._format_scenario_content(
                    name=scn.name, content=scn.markdown, static_prompt=static_prompt
                )
            )

            # Build summary + formatted scenario content first, then extract tools
            summary, scenario_prompt = await asyncio.gather(
                summary_task, chunk_task, return_exceptions=True
            )

            # Handle exceptions individually
            if isinstance(summary, Exception):
                logger.error(f"Summary failed for {scn.name}: {summary}")
                summary = f"**{scn.name}**: Handle {scn.name.lower()} requests appropriately."
            if isinstance(scenario_prompt, Exception):
                logger.error(f"Chunk format failed for {scn.name}: {scenario_prompt}")
                scenario_prompt = _format_scenario_static(scn.name, scn.markdown)

            # Deterministically extract tools from the original scenario text
            # (avoid LLM-induced formatting in scenario_prompt)
            try:
                allowed_tools = await SectionalPromptService._extract_tools(
                    text=scn.markdown,
                    agent_actions=agent_actions,
                    executable_code_blocks=executable_code_blocks,
                    verify=verify_tool_membership,
                )
            except Exception as e:
                logger.error(f"Tool extraction failed for {scn.name}: {e}")
                allowed_tools = []

            return ScenarioSection(
                id=scn.name.lower().replace(" ", "_"),
                name=scn.name,
                scenario_prompt=str(scenario_prompt),
                allowed_tools=list(allowed_tools or []),
                summary=str(summary),
            )
        except Exception as e:
            logger.error(f"Failed building scenario {getattr(scn, 'name', 'unknown')}: {e}")
            return None

    @staticmethod
    def _build_base_content(
        policy: AgentPolicyType,
        transfer_reasons: Optional[List[TransferReason]],
    ) -> str:
        sections: List[str] = []

        # Overrides
        if policy.overrides and policy.overrides.markdown:
            sections.append(
                f"File Name=[{policy.overrides.name}]\n\n{policy.overrides.markdown}\n\n"
            )

        # Supporting docs
        for doc in policy.supporting_docs:
            if doc.markdown:
                sections.append(f"File Name=[{doc.name}]\n\n{doc.markdown}\n\n")

        # Rules
        if policy.rules and policy.rules.markdown:
            sections.append(
                f"File Name=[{policy.rules.name}]\n\n{policy.rules.markdown}\n\n"
            )

        # Transfer reasons
        if transfer_reasons:
            tr_lines = [
                f"\n\n# Transfer Reasons\nAny time you call the {TRANSFER_CONVERSATION_TOOL_CALL_NAME}(reason: str) tool, you must use one of the following reasons. You cannot use any other reason.\n"
            ]
            for reason in transfer_reasons:
                tr_lines.append(f"- Reason: '{reason.name}': {reason.description}\n")
            sections.append("".join(tr_lines))

        # Brand
        if policy.brand and policy.brand.markdown:
            sections.append(
                f"File Name=[{policy.brand.name}]\n\n{policy.brand.markdown}\n\n"
            )

        return "".join(sections)

    @staticmethod
    async def _generate_base_prompt(
        base_content: str,
        agent_type: Optional[AgentType] = None,
        org_name: Optional[str] = None,
        static_prompt: bool = False,
    ) -> str:
        # Prepare voice response guidelines for post-generation append
        guidelines_str = None
        if agent_type == AgentType.VOICE:
            try:
                guidelines_str = VOICE_RESPONSE_GUIDELINES.format(
                    voice_response_separator=VOICE_RESPONSE_SEPARATOR,
                    org_name=org_name,
                ).rstrip()
            except Exception:
                # Best-effort; if formatting fails, proceed without guidelines
                guidelines_str = None

        if static_prompt:
            # Use static prompt and return base content directly
            if guidelines_str:
                return f"{base_content.rstrip()}\n\n{guidelines_str}"
            return base_content

        full_content = base_content
        user_message = POLICY_USER_MESSAGE.format(policy_content=full_content)
        messages = [
            OpenAIMessage(role="system", content=BASE_PROMPT),
            OpenAIMessage(role="user", content=user_message),
        ]
        try:
            response = await LiteLLMClient.get_gemini_thinking_regular_response(
                messages=messages,
                metadata={"pipeline": "sectional_base_prompt_build"},
                timeout=240
            )
            response = _strip_jinja_backticks(response)
            # Append voice response guidelines after generation (matches legacy flow)
            if guidelines_str:
                return f"{response.rstrip()}\n\n{guidelines_str}"
            return response
        except Exception as e:
            logger.error(f"Failed to generate base prompt: {e}")
            raise

    @staticmethod
    async def _generate_scenario_summary(name: str, content: str) -> str:
        try:
            response = await LiteLLMClient.get_gemini_thinking_regular_response(
                messages=[
                    OpenAIMessage(role="system", content=SCENARIO_SUMMARY_TEMPLATE),
                    OpenAIMessage(
                        role="user",
                        content=f"Scenario Name: {name}\nScenario Content: {content}",
                    ),
                ],
                metadata={"pipeline": "scenario_summary_build"},
                timeout=240
            )
            response = _strip_jinja_backticks(response)
            return f"**{name}**: {response.strip()}"
        except Exception as e:
            logger.error(f"Failed to summarize scenario {name}: {e}")
            return f"**{name}**: Handle {name.lower()} requests appropriately."

    @staticmethod
    async def _format_scenario_content(name: str, content: str, static_prompt: bool = False) -> str:
        if static_prompt:
            # Use static prompt and return formatted scenario content directly
            return _format_scenario_static(name, content)

        messages = [
            OpenAIMessage(role="system", content=SCENARIO_PROMPT_TEMPLATE),
            OpenAIMessage(
                role="user",
                content=f"Scenario Name: {name}\n\nScenario Content:\n{content}",
            ),
        ]
        try:
            response = await LiteLLMClient.get_gemini_thinking_regular_response(
                messages=messages,
                metadata={"pipeline": "scenario_chunk_format"},
                timeout=240
            )
            response = _strip_jinja_backticks(response)
            return response.strip()
        except Exception as e:
            logger.error(f"Failed to format scenario {name}: {e}")
            return _format_scenario_static(name, content)

    @staticmethod
    async def _extract_tools(
        text: str,
        agent_actions: List[LLMActionModel],
        executable_code_blocks: List[ExecutableCode] | None = None,
        verify: bool = True,
    ) -> List[str]:
        """
        Deterministic tool extraction from text by scanning BACKTICKED code spans ONLY
        (e.g., `tool_name()` or `tool_name`). Keeps only names that exist in the
        provided agent_actions or active executable_code_blocks.
        """
        if not text:
            return []

        # Build the allowed tool name set from actions + active executable code blocks
        known_tool_names = {a.name for a in (agent_actions or [])}
        if executable_code_blocks:
            known_tool_names |= {
                c.name for c in executable_code_blocks if getattr(c, "is_active", True)
            }
        # When verify is True, if we have no known tools, nothing can be allowed
        if verify and not known_tool_names:
            return []

        found: set[str] = set()

        try:
            # Extract names from backticked code spans ONLY
            # Example matches: `mark_order_as_delivered()`, `contact_customer`, `transfer_conversation()`
            for span in re.findall(r"`([^`]+)`", text):
                # function calls in the span
                for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", span):
                    name = m.group(1)
                    if (not verify) or (name in known_tool_names):
                        found.add(name)
                # bare names in the span
                for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", span):
                    name = m.group(1)
                    if (not verify) or (name in known_tool_names):
                        found.add(name)

            return sorted(found)
        except Exception as e:
            logger.error(f"Failed deterministic tool extraction: {e}")
            return sorted(found)
