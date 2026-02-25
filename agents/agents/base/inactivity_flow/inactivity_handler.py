import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from livekit.agents import llm
from livekit.agents.llm.chat_context import ChatMessage, FunctionCall, FunctionCallOutput
from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import OpenAIMessage

from agents.base.inactivity_flow.prompt import (
    CONTEXTUAL_INACTIVITY_PROMPT,
    CONTEXTUAL_INACTIVITY_USER_PROMPT,
)
from agents.base.types import AgentType
from agents.chat.chat_config import ChatAgentConfig
from clients.llm_client import LLMClient
from logger import GlobalLogger
from voice.pipeline.voice_config import VoiceAgentConfig

# allow for a generic type to be returned in the say function
T = TypeVar("T")
DEFAULT_INACTIVITY_MESSAGE = "Hey, are you still there?"


class InactivityResponse(BaseModel):
    wait_seconds: int
    message: str


class InactivityHandler:
    def __init__(
        self,
        config: ChatAgentConfig | VoiceAgentConfig,
        send_message: Callable[[str, bool], Awaitable[T]],
        end_conversation: Callable[[str], Awaitable[T]] | None = None,
        # Functions that always return the latest chat context / history
        get_chat_ctx: Callable[[], llm.ChatContext] | None = None,
        get_chat_history: Callable[[], list[OpenAIMessage]] | None = None,
    ):
        """Create a new InactivityHandler.

        Args:
            config: The agent configuration (voice or chat).
            send_message: Callback for sending inactivity messages.
            end_conversation: Callback to terminate the conversation.
            get_chat_ctx: Callable that returns the latest ``llm.ChatContext`` (required for voice).
            get_chat_history: Callable that returns the latest list of ``OpenAIMessage`` (required for chat).
        """

        self.config = config
        self.enabled = config.inactivity_config.enabled
        self.steps = config.inactivity_config.steps
        self.close_at_end = (
            config.inactivity_config.close_at_end if end_conversation is not None else False
        )

        # Dynamic analysis fields
        self.min_timeout = config.inactivity_config.min_timeout
        self.max_timeout = config.inactivity_config.max_timeout

        self.send_message = send_message
        self.end_conversation = end_conversation
        self._timeout_task: asyncio.Task | None = None
        # Regular inactivity steps index
        self._current_step_index = 0
        # Initial (pre-user-message) inactivity steps index
        self._current_initial_step_index = 0
        self.goodbye_message_started = False

        # Store the callable getters
        self._get_chat_ctx = get_chat_ctx
        self._get_chat_history = get_chat_history

        # Determine agent type and validate that the correct callable is provided
        if isinstance(config, VoiceAgentConfig):
            self.agent_type = AgentType.VOICE
            if self._get_chat_ctx is None:
                raise ValueError("get_chat_ctx callable is required for voice pipeline")
        else:
            self.agent_type = AgentType.CHAT
            if self._get_chat_history is None:
                raise ValueError("get_chat_history callable is required for chat agent")

        # Initialize user_has_spoken based on any existing history (e.g., resumed sessions)
        self._user_has_spoken = self._has_user_message()

    def _fallback_wait(self, elapsed: int, max_timeout: int) -> int:
        """Compute a bounded fallback wait respecting configured max_timeout.

        Caps fallback to 30s but never exceeds the configured max_timeout,
        and never returns negatives after subtracting elapsed analysis time.
        """
        return max(0, min(30, max_timeout) - elapsed)

    def reset(self):
        """Reset the inactivity handler state.
        Should be called when user speaks to re-enable inactivity detection."""
        if self.goodbye_message_started:
            return

        # After the first user message, the initial inactivity path should not be used again
        self._user_has_spoken = True
        self._current_step_index = 0
        self._current_initial_step_index = 0
        self.stop_timer()

    def start_timer(self):
        """Start or restart the inactivity timer (initial or regular)."""
        if not self.enabled or self.goodbye_message_started:
            return

        if self._timeout_task:
            self._timeout_task.cancel()

        self._timeout_task = asyncio.create_task(self._handle_timeout())

    def stop_timer(self):
        if self.goodbye_message_started:
            return

        if self._timeout_task:
            self._timeout_task.cancel()

        self._timeout_task = None

    def _get_chat_history_as_string(self, user_only: bool = False):
        final_str = ""

        if self.agent_type == AgentType.VOICE:
            chat_ctx = self._get_chat_ctx() if self._get_chat_ctx else None
            if not chat_ctx:
                return final_str

            for msg in chat_ctx.items:
                if isinstance(msg, ChatMessage) and msg.role == "user":
                    final_str += f"User: {msg.content}\n"
                elif isinstance(msg, (ChatMessage, FunctionCall, FunctionCallOutput)):
                    if not user_only:
                        if isinstance(msg, ChatMessage) and msg.role == "assistant" and msg.content:
                            final_str += f"Assistant: {msg.content}\n"
                        if isinstance(msg, FunctionCall):
                            final_str += f" with tool call: {msg.name}\n"
                        if isinstance(msg, FunctionCallOutput):
                            final_str += f" with output: {msg.output}\n"

        else:  # AgentType.CHAT
            chat_history = self._get_chat_history() if self._get_chat_history else None
            if not chat_history:
                return final_str

            for msg in chat_history:
                if msg.role == "user":
                    final_str += f"User: {msg.content}\n"
                elif msg.role == "assistant":
                    if msg.content:
                        final_str += f"Assistant: {msg.content}\n"
                    if msg.tool_calls:
                        final_str += f"Tool calls: {msg.tool_calls}\n"

        return final_str

    def _has_user_message(self) -> bool:
        """Detect whether any user message exists in the current conversation history."""
        try:
            if self.agent_type == AgentType.VOICE:
                chat_ctx = self._get_chat_ctx() if self._get_chat_ctx else None
                if not chat_ctx:
                    return False
                for msg in chat_ctx.items:
                    if isinstance(msg, ChatMessage) and msg.role == "user" and msg.content:
                        return True
                return False
            else:
                chat_history = self._get_chat_history() if self._get_chat_history else None
                if not chat_history:
                    return False
                return any(m.role == "user" and m.content for m in chat_history)
        except Exception:
            return False

    def _get_active_inactivity_state(self) -> dict[str, Any]:
        """Decide whether to use initial or regular inactivity and return parameters.

        Policy:
        - Before first user message (self._user_has_spoken == False), if initial is enabled
          and has steps, use initial path.
        - Otherwise use regular inactivity.
        """
        initial_cfg = self.config.inactivity_config.initial
        use_initial = (
            not self._user_has_spoken and initial_cfg.enabled and len(initial_cfg.steps) > 0
        )

        if use_initial:
            return {
                "use_initial": True,
                "steps": initial_cfg.steps,
                "idx": self._current_initial_step_index,
                "min_timeout": initial_cfg.timeout,
                "max_timeout": initial_cfg.timeout,
                # Only honor close_at_end when we can actually end the conversation
                "close_at_end": initial_cfg.close_at_end
                if self.end_conversation is not None
                else False,
            }

        return {
            "use_initial": False,
            "steps": self.steps,
            "idx": self._current_step_index,
            "min_timeout": self.min_timeout,
            "max_timeout": self.max_timeout,
            "close_at_end": self.close_at_end if self.end_conversation is not None else False,
        }

    async def _get_inactivity_message_for(
        self,
        steps: list[dict[str, Any]] | list[Any],
        step_index: int,
        min_timeout: int,
        max_timeout: int,
    ) -> dict[str, Any]:
        """Single call to get both timeout and message using dynamic analysis for a given step set."""
        start_time = time.monotonic()
        max_inactivity_steps = len(steps)
        current_step = steps[step_index]
        sample_msgs = current_step.sample_messages

        if len(sample_msgs) == 0:
            GlobalLogger.error("No sample messages provided, this should never happen")
            sample_msgs = [DEFAULT_INACTIVITY_MESSAGE]

        # Get language safely without mutating the config
        if hasattr(self.config, "language") and self.config.language:
            target_language = (
                self.config.language.value
                if self.config.language.value != "multi"
                else "Unspecified"
            )
        else:
            # ChatAgentConfig doesn't have language, default to unspecified
            GlobalLogger.info("Config doesn't have language attribute, using unspecified")
            target_language = "Unspecified"

        GlobalLogger.info(f"Target language: {target_language}")

        # Determine the interaction type for the prompt ("voice call" or "chat")
        conversation_type = "voice call" if self.agent_type == AgentType.VOICE else "chat"

        system_prompt = CONTEXTUAL_INACTIVITY_PROMPT.format(
            conversation_history=self._get_chat_history_as_string(),
            conversation_type=conversation_type,
            min_timeout=min_timeout,
            max_timeout=max_timeout,
            max_inactivity_steps=max_inactivity_steps,
        )

        user_prompt = CONTEXTUAL_INACTIVITY_USER_PROMPT.format(
            current_step_index=step_index + 1,
            max_inactivity_steps=max_inactivity_steps,
            sample_messages=json.dumps(sample_msgs),
            target_language=target_language,
        )

        messages = [
            OpenAIMessage(role="system", content=system_prompt),
            OpenAIMessage(role="user", content=user_prompt),
        ]

        try:
            result = await asyncio.wait_for(
                LLMClient.get_structured_response(
                    messages=messages,
                    response_model=InactivityResponse,
                    model=Models.GPT_5_NANO.value,
                    temperature=1.0,
                    reasoning_effort="minimal",
                ),
                timeout=15,
            )
            elapsed = int(time.monotonic() - start_time)

            wait_seconds = max(0, result.wait_seconds - elapsed)
            message = result.message

            GlobalLogger.info(
                f"Dynamic analysis result - Wait: {wait_seconds}s (after subtracting {elapsed}s), Message: {message}"
            )

            return {
                "wait_seconds": wait_seconds,
                "message": message,
            }

        except TimeoutError:
            elapsed = int(time.monotonic() - start_time)
            GlobalLogger.warning("Dynamic analysis timed out after 15s – using fallback message")
            return {
                "wait_seconds": self._fallback_wait(elapsed, max_timeout),
                "message": sample_msgs[0],
            }
        except Exception as e:
            elapsed = int(time.monotonic() - start_time)
            GlobalLogger.error(f"Dynamic analysis failed: {e}. Falling back to default.")
            return {
                "wait_seconds": self._fallback_wait(elapsed, max_timeout),
                "message": sample_msgs[0],
            }

    async def _handle_timeout(self):
        if not self.enabled:
            return

        # Decide whether to use initial or regular inactivity config
        state = self._get_active_inactivity_state()
        use_initial = state["use_initial"]
        steps = state["steps"]
        idx = state["idx"]
        min_timeout = state["min_timeout"]
        max_timeout = state["max_timeout"]
        close_at_end = state["close_at_end"]

        # Exhausted checks
        if idx > len(steps):
            return
        if idx == len(steps):
            if close_at_end:
                # Give a grace period before ending
                await asyncio.sleep(20)
                self.goodbye_message_started = True
                await self.end_conversation("inactivity")
                # Increment index to prevent re-entering this block
                if use_initial:
                    self._current_initial_step_index += 1
                else:
                    self._current_step_index += 1
                return
            # Not closing: switch to regular path if initial exhausted, otherwise advance regular
            if use_initial:
                # Initial path is one-shot: mark as spoken to disable initial henceforth
                self._user_has_spoken = True
                self._current_step_index = 0
            else:
                self._current_step_index += 1
            self.start_timer()
            return

        # Get response (timeout + message)
        if use_initial:
            # Initial path (pre-first-user-message): no dynamic analysis, uses fixed timeout
            timeout = min_timeout
            try:
                message = (
                    steps[idx].sample_messages[0]
                    if steps[idx].sample_messages
                    else DEFAULT_INACTIVITY_MESSAGE
                )
            except Exception:
                message = DEFAULT_INACTIVITY_MESSAGE
        else:
            # Regular path: always call LLM for adapted message
            result = await self._get_inactivity_message_for(
                steps=steps,
                step_index=idx,
                min_timeout=min_timeout,
                max_timeout=max_timeout,
            )

            # Check the use_dynamic_timeout toggle to decide which timeout to use
            use_dynamic = self.config.inactivity_config.use_dynamic_timeout
            if use_dynamic:
                # Dynamic mode: use LLM-determined timeout
                timeout = result["wait_seconds"]
            else:
                # Fixed mode: use per-step timeout, discard LLM's timeout
                current_step = steps[idx]
                timeout = current_step.timeout
                GlobalLogger.info(
                    f"Using FIXED timeout: {timeout}s (per-step config, LLM suggested {result['wait_seconds']}s)"
                )

            message = result["message"]

        await asyncio.sleep(timeout)

        GlobalLogger.info(
            f"Inactivity message: {message}. Current step: {idx} (initial={use_initial}) \n\n\n"
        )

        # Increment the step before sending the message
        if use_initial:
            self._current_initial_step_index += 1
        else:
            self._current_step_index += 1

        await self.send_message(message, allow_interruptions=True)

        # Move to next step and restart timer
        self.start_timer()
