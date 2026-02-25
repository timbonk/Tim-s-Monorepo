import asyncio
import contextlib
import hashlib
import hmac
import json
import time
from collections.abc import Coroutine
from typing import Any

from fastapi import APIRouter, Request, Response
from shared.schemas import OpenAIMessage
from shared.utils.vault import get_secret_async

from agents.base.types import AgentType, SupportedChannel
from agents.chat.chat_agent import ChatAgent
from agents.chat.chat_config import create_chat_agent_config
from agents.chat.metrics.chat_metrics_manager import ChatMetricsManager
from clients.giga_support_client import GigaSupportClient
from code_executor.modal_sandbox_executor import ModalSandboxExecutor

# Slack communication manager
from communication_manager.slack import SlackCommunicationManager
from communication_manager.types import UserMessage
from logger import GlobalLogger
from models.slack_types import ResolvedSlackRoute
from utils.secrets_manager import TeamSecretsManager

router = APIRouter()


# ---------------------------------------------------------------------------------
# Best-effort in-memory dedupe for Slack event_ids
# ---------------------------------------------------------------------------------
_SEEN_EVENT_IDS: dict[str, float] = {}
_SEEN_EVENT_TTL_SECONDS = 300
_BACKGROUND_EVENT_TASKS: set[asyncio.Task[None]] = set()


def _log_background_task_error(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    with contextlib.suppress(Exception):
        exc = task.exception()
        if exc is not None:
            GlobalLogger.error(f"Slack background task failed: {exc}")


def _schedule_background_event_task(coro: Coroutine[Any, Any, None]) -> None:
    task = asyncio.create_task(coro)
    _BACKGROUND_EVENT_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_EVENT_TASKS.discard)
    task.add_done_callback(_log_background_task_error)


def _is_duplicate_event(event_id: str | None) -> bool:
    if not event_id:
        return False
    now = time.time()
    # Purge expired
    expired_keys = [k for k, exp in _SEEN_EVENT_IDS.items() if exp < now]
    for k in expired_keys:
        _SEEN_EVENT_IDS.pop(k, None)
    # Check and set
    if event_id in _SEEN_EVENT_IDS:
        return True
    _SEEN_EVENT_IDS[event_id] = now + _SEEN_EVENT_TTL_SECONDS
    return False


def verify_slack_signature(request: Request, body: bytes, signing_secret: str) -> bool:
    try:
        slack_signature = request.headers.get("X-Slack-Signature", "")
        slack_timestamp = request.headers.get("X-Slack-Request-Timestamp", "0")
        # Reject if timestamp too old (> 5 min)
        now = int(time.time())
        try:
            ts_int = int(slack_timestamp)
        except Exception:
            return False
        if abs(now - ts_int) > 60 * 5:
            return False

        basestring = f"v0:{slack_timestamp}:{body.decode('utf-8')}"
        computed_signature = (
            "v0="
            + hmac.new(
                signing_secret.encode("utf-8"), basestring.encode("utf-8"), hashlib.sha256
            ).hexdigest()
        )
        return hmac.compare_digest(computed_signature, slack_signature)
    except Exception as e:
        GlobalLogger.error(f"Slack signature verification error: {e}")
        return False


def strip_bot_mention(text: str, bot_user_id: str) -> str:
    if not text:
        return ""
    prefix = f"<@{bot_user_id}>"
    stripped = text
    if stripped.startswith(prefix):
        stripped = stripped[len(prefix) :]
    return stripped.strip()


@router.post("/events")
async def slack_events(request: Request) -> Response:
    try:
        signing_secret = await get_secret_async("SLACK_SIGNING_SECRET")
        raw_body = await request.body()

        # Slack URL verification
        try:
            payload = json.loads(raw_body or b"{}")
        except Exception:
            payload = {}

        if payload.get("type") == "url_verification":
            challenge = payload.get("challenge")
            return Response(
                content=json.dumps({"challenge": challenge}), media_type="application/json"
            )

        if not signing_secret or not verify_slack_signature(request, raw_body, signing_secret):
            return Response(status_code=401, content="invalid_signature")

        # Event callback
        if payload.get("type") != "event_callback":
            return Response(status_code=200)

        event: dict = payload.get("event", {})
        GlobalLogger.info(f"Slack event: {event}")
        # Ignore bot messages and edits
        if event.get("subtype") in {"bot_message", "message_changed"}:
            return Response(status_code=200)

        # Ignore generic bot-originated events
        if event.get("bot_id"):
            return Response(status_code=200)

        if not event.get("user"):
            return Response(status_code=200)

        event_type = event.get("type")
        channel_type = event.get("channel_type")
        # Only process app_mention or DMs
        if event_type not in {"app_mention", "message"}:
            return Response(status_code=200)
        if event_type == "message" and channel_type != "im":
            return Response(status_code=200)
        event_id = payload.get("event_id")
        if _is_duplicate_event(event_id):
            return Response(status_code=200)

        # Spawn background task for processing
        _schedule_background_event_task(handle_event(payload))
        return Response(status_code=200)
    except Exception as e:
        GlobalLogger.error(f"Slack events handler error: {e}")
        # Always return 200 to Slack for non-security errors to avoid retries
        return Response(status_code=200)


async def handle_event(payload: dict[str, Any]) -> None:
    sandbox_executor = None
    try:
        event: dict = payload.get("event", {})
        team_id: str | None = payload.get("team_id") or (
            payload.get("authorizations", [{}])[0] or {}
        ).get("team_id")
        channel_id: str | None = event.get("channel")
        user_id: str | None = event.get("user")
        ts: str | None = event.get("ts")
        thread_ts: str | None = event.get("thread_ts") or ts
        text: str = event.get("text", "")

        if not (team_id and channel_id and thread_ts):
            return

        # Resolve route + token from giga_support
        try:
            route_dict: dict[str, Any] = await GigaSupportClient.resolve_slack_route(
                team_id=team_id, channel_id=channel_id
            )
            route: ResolvedSlackRoute = ResolvedSlackRoute(**route_dict)
        except Exception as e:
            GlobalLogger.info(f"No Slack route for team={team_id} channel={channel_id}: {e}")
            return

        org_id = route.org_id
        bot_access_token = route.bot_access_token
        bot_user_id = route.bot_user_id or ""
        agent_template_id = route.agent_template_id
        effective_agent_id = route.effective_agent_id

        # Ignore messages authored by our bot
        if user_id and bot_user_id and user_id == bot_user_id:
            return

        # Also ignore bot_id in case Slack sets it differently here
        if event.get("bot_id"):
            return

        # If no routing found
        if not (bot_access_token and (agent_template_id or effective_agent_id)):
            return

        # Strip mention text for app_mention
        cleaned_text = strip_bot_mention(text, bot_user_id) if bot_user_id else text

        # Fetch agent config: pass exactly one of agent_id or agent_template_id
        if effective_agent_id:
            agent_details = await GigaSupportClient.get_agent_details(
                agent_id=effective_agent_id,
                org_id=org_id,
                channel=SupportedChannel.CHAT,
            )
        else:
            agent_details = await GigaSupportClient.get_agent_details(
                agent_template_id=agent_template_id,
                org_id=org_id,
                channel=SupportedChannel.CHAT,
            )

        # Instantiate config
        agent_type = agent_details.get("agent_type", AgentType.CHAT)
        if agent_type != AgentType.CHAT:
            return
        chat_config = create_chat_agent_config(agent_details)

        # Conversation IDs: keep Slack thread stable as single conversation
        external_conversation_id = f"slack:{team_id}:{channel_id}:{thread_ts}"
        conversation_id = external_conversation_id

        # Try to fetch existing transcript for this thread to resume context
        initial_history: list[OpenAIMessage] = []
        try:
            index = ChatMetricsManager.get_index(chat_config)
            existing = await ChatMetricsManager.elastic_client.get_doc(index, conversation_id)
            if existing and isinstance(existing.get("messages"), list):
                initial_history = [OpenAIMessage(**m) for m in existing.get("messages")]
        except Exception:
            # Best-effort; if ES is unavailable or doc not found, proceed with empty history
            pass

        # Build Slack communication manager
        comm = SlackCommunicationManager(
            conversation_id=conversation_id,
            team_id=team_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            bot_token=bot_access_token,
            max_turns=1,
        )

        # Seed user message
        comm.seed_user_message(UserMessage(content=cleaned_text))

        # Build agent
        initialization_values = {
            "slack": {
                "team_id": team_id,
                "channel_id": channel_id,
                "thread_ts": thread_ts,
                "user_id": user_id,
            }
        }

        # Initialize secrets manager and sandbox executor
        secrets_manager = TeamSecretsManager(team_id=chat_config.team_id)
        await secrets_manager.init()

        sandbox_executor = ModalSandboxExecutor(
            llm_actions=chat_config.actions,
            name=conversation_id,
            timeout=3600,  # 1 hour default for Slack sessions
        )
        await sandbox_executor.init()

        agent = ChatAgent(
            communication_manager=comm,
            conversation_id=conversation_id,
            chat_agent_config=chat_config,
            initialization_values=initialization_values,
            initial_conversation_history=initial_history,
            is_resumed=bool(initial_history),
            external_conversation_id=external_conversation_id,
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )

        # Zero-out delays
        agent.min_delay_after_user = 0
        agent.min_delay_after_agent = 0

        await agent.initialize()
        await agent.start()

        # Update transcript in ES (keep status as processing)
        # Best-effort; do not block Slack flow on metrics update failures
        with contextlib.suppress(Exception):
            await ChatMetricsManager.update_messages(
                config=chat_config,
                conversation_id=conversation_id,
                messages=agent.chat_history,
            )
    except Exception as e:
        GlobalLogger.error(f"Slack handle_event error: {e}")
    finally:
        # Cleanup sandbox executor if it was initialized
        if sandbox_executor:
            await sandbox_executor.close()
