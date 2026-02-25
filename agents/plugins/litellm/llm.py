from __future__ import annotations

import asyncio
import base64
import contextlib
import time
import traceback
from dataclasses import dataclass
from typing import Any

# Third-party imports
import openai
from litellm import Router
from litellm.types.utils import StreamingChoices

# LiveKit imports
from livekit import rtc
from livekit.agents import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    llm,
    utils,
)
from livekit.agents.llm import ToolChoice
from livekit.agents.llm.chat_context import ChatContext
from livekit.agents.llm.llm import FunctionToolCall
from livekit.agents.llm.tool_context import (
    RawFunctionTool,
    RawFunctionToolInfo,
    get_raw_function_info,
    is_function_tool,
    is_raw_function_tool,
)
from livekit.agents.types import (
    DEFAULT_API_CONNECT_OPTIONS,
    NOT_GIVEN,
    APIConnectOptions,
    NotGivenOr,
)
from livekit.agents.voice.agent_activity import _SpeechHandleContextVar
from shared.enums import Models
from shared.schemas.model_config import ModelConfig
from shared.utils.reasoning_utils import apply_reasoning_effort_to_completion_params
from shared.utils.verbosity_utils import apply_verbosity_to_completion_params

from clients.router import SUPPORTED_MODELS
from clients.router import router as default_router
from logger import GlobalLogger
from utils.message_utils import role_from_chat_item

CACHE_CONTROL_KEY = "cache_control"
CACHE_CONTROL_VALUE = {"type": "ephemeral"}

HEDGE_TARGETS: dict[str, str] = {
    "gpt-4.1": "azure/gpt-4.1",
    "gpt-4.1-mini": "azure/gpt-4.1-mini",
    "gpt-4.1-nano": "azure/gpt-4.1-nano",
    "gpt-4o": "azure/gpt-4o",
    "gpt-4o-mini": "azure/gpt-4o-mini",
    "gpt-5": "azure/gpt-5",
    "gpt-5-mini": "azure/gpt-5-mini",
    "gpt-5-nano": "azure/gpt-5-nano",
    "gpt-5.1": "azure/gpt-5.1",
}


@dataclass
class LLMOptions:
    model: Models
    user: NotGivenOr[str]
    temperature: NotGivenOr[float]
    parallel_tool_calls: NotGivenOr[bool]
    tool_choice: NotGivenOr[ToolChoice]
    top_k: NotGivenOr[int]
    n: NotGivenOr[int]
    max_tokens: NotGivenOr[int]


class LLM(llm.LLM):
    _opts: LLMOptions

    def __init__(
        self,
        *,
        model_config: ModelConfig,
        user: NotGivenOr[str] = None,
        temperature: NotGivenOr[float] = 0.0,
        parallel_tool_calls: NotGivenOr[bool] = False,
        tool_choice: NotGivenOr[ToolChoice] = "auto",
        top_k: NotGivenOr[int] = None,
        max_tokens: NotGivenOr[int] = None,
        router: Router = default_router,
        enable_hedging: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """
        Create a new instance of LiteLLM wrapper.

        Args:
            model_config: The model configuration (ModelConfig with model and reasoning_effort)
            api_key: API key for the model provider
            base_url: Optional base URL for the API
            user: Optional user identifier
            temperature: Optional temperature parameter for generation
            tool_choice: Tool choice configuration
        """
        super().__init__()

        # Extract model from config for internal use
        model = model_config.model
        if model not in SUPPORTED_MODELS:
            raise ValueError(f"Model {model} not supported")

        # Store model_config for reasoning_effort access
        self._model_config = model_config

        self._opts = LLMOptions(
            model=model,
            user=user,
            temperature=temperature,
            parallel_tool_calls=parallel_tool_calls,
            tool_choice=tool_choice,
            top_k=top_k,
            max_tokens=max_tokens,
            n=1,  # How many separate completion choices (responses) the model should generate
        )

        self._router = router
        self._hedging_enabled = enable_hedging
        self._metadata = metadata

    def chat(
        self,
        *,
        chat_ctx: llm.ChatContext,
        tools: list[RawFunctionTool] | None = None,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
        parallel_tool_calls: NotGivenOr[bool] = NOT_GIVEN,
        tool_choice: NotGivenOr[ToolChoice] = NOT_GIVEN,
        extra_kwargs: NotGivenOr[dict[str, Any]] = NOT_GIVEN,
    ) -> LLMStream:
        if not tools:
            tools = []

        for tool in tools:
            if is_function_tool(tool):
                GlobalLogger.error(
                    "Received a FunctionTool, but only RawFunctionTool is supported. Tool will be filtered out."
                )

        tools = [tool for tool in tools if is_raw_function_tool(tool)]

        return LLMStream(
            self,
            chat_ctx=chat_ctx,
            tools=tools,
            conn_options=DEFAULT_API_CONNECT_OPTIONS,
            router=self._router,
        )


class LLMStream(llm.LLMStream):
    def __init__(
        self,
        llm: LLM,
        *,
        chat_ctx: ChatContext,
        tools: list[RawFunctionTool],
        conn_options: APIConnectOptions,
        router: Router = default_router,
    ) -> None:
        super().__init__(llm, chat_ctx=chat_ctx, tools=tools, conn_options=conn_options)

        if llm._opts.parallel_tool_calls:
            GlobalLogger.warning(
                "Parallel tool calls are enabled. They should always be disabled to avoid litellm issues."
            )

        self._model = llm._opts.model
        self._model_config = llm._model_config
        self._temperature = llm._opts.temperature
        self._tool_choice = llm._opts.tool_choice
        self._parallel_tool_calls = llm._opts.parallel_tool_calls
        self._router = router
        self._tools = tools
        self._n = llm._opts.n
        self._llm = llm

        self._request_id = ""
        self._input_tokens = 0
        self._cache_creation_tokens = 0
        self._cache_read_tokens = 0
        self._output_tokens = 0

        self._function_calls_info: list[FunctionToolCall] = []

        # Whether hedging is enabled for this particular LLM call
        self._hedging_enabled = getattr(llm, "_hedging_enabled", False)

    async def _run(self) -> None:
        self._tool_call_id: str | None = None
        self._fnc_name: str | None = None
        self._fnc_raw_arguments: str | None = None
        self._tool_index: int | None = None
        retryable = True

        try:
            # Convert RawFunctionTool to litellm format
            tools: list[dict[str, Any]] = []
            for t in self._tools:
                raw_function_tool: RawFunctionToolInfo = get_raw_function_info(t)

                tools.append(
                    {
                        "type": "function",
                        "function": {
                            **raw_function_tool.raw_schema,
                        },
                    }
                )

            # Mark the last tool for prompt caching if available
            if self._model.should_enable_prompt_caching() and tools and len(tools) > 0:
                tools[len(tools) - 1][CACHE_CONTROL_KEY] = CACHE_CONTROL_VALUE

            GlobalLogger.info(
                f"Sending request to {self._model!s} with messages: {build_llm_messages(self._model, self._chat_ctx, id(self))} and tools: {tools}"
            )

            # Start with configured temperature; apply_reasoning_effort_to_completion_params
            # will override to 1.0 when reasoning is actually enabled.
            temperature = self._temperature

            # Build common kwargs for completion calls
            acompletion_kwargs = {
                "messages": build_llm_messages(self._model, self._chat_ctx, id(self)),
                "temperature": temperature,
                "stream": True,
                "tools": tools,
                "parallel_tool_calls": self._parallel_tool_calls,
                "tool_choice": self._tool_choice,
                "user": None,
                "n": self._n,
                "drop_params": True,
            }

            metadata = self._llm._metadata or {}

            # Inject speech_id from current LiveKit turn (if any)
            try:
                speech_handle = _SpeechHandleContextVar.get()
                if speech_handle and speech_handle.id:
                    metadata["speech_id"] = speech_handle.id
                    GlobalLogger.info(f"Speech ID: {speech_handle.id}")
            except Exception:
                pass

            # Attach correlation metadata if available
            if metadata:
                acompletion_kwargs["metadata"] = metadata

            # Apply reasoning effort and verbosity configuration to completion params
            if self._model_config:
                apply_reasoning_effort_to_completion_params(
                    completion_params=acompletion_kwargs,
                    reasoning_effort=self._model_config.reasoning_effort,
                    model=self._model,
                )
                apply_verbosity_to_completion_params(
                    completion_params=acompletion_kwargs,
                    verbosity=self._model_config.verbosity,
                    model=self._model,
                )

            # Some models (e.g., GPT-5 family) may not support temperature; drop it proactively
            model_name = str(self._model)
            if model_name.startswith("gpt-5"):
                with contextlib.suppress(KeyError):
                    del acompletion_kwargs["temperature"]

            # If this model has a hedge target, race the two requests and
            # stream the winner (first token wins)
            hedge_model = HEDGE_TARGETS.get(str(self._model)) if self._hedging_enabled else None

            if hedge_model:
                GlobalLogger.info(
                    f"Hedging request for model {self._model} with hedge {hedge_model}"
                )
                stream = self._hedged_stream(
                    primary_model=str(self._model),
                    hedge_model=hedge_model,
                    **acompletion_kwargs,
                )
            else:
                # Standard single request path
                stream = await self._router.acompletion(
                    model=str(self._model),
                    **acompletion_kwargs,
                )

            async for chunk in stream:
                for choice in chunk.choices:
                    chat_chunk = self._parse_choice(chunk.id, choice)
                    if chat_chunk is not None:
                        retryable = False
                        self._event_ch.send_nowait(chat_chunk)

                usage = chunk.get("usage", None)

                if usage is not None:
                    self._event_ch.send_nowait(
                        llm.ChatChunk(
                            id=chunk.id,
                            request_id=self._request_id,
                            usage=llm.CompletionUsage(
                                completion_tokens=self._output_tokens,
                                prompt_tokens=self._input_tokens,
                                total_tokens=self._input_tokens
                                + self._output_tokens
                                + self._cache_creation_tokens
                                + self._cache_read_tokens,
                                cache_creation_input_tokens=self._cache_creation_tokens,
                                cache_read_input_tokens=self._cache_read_tokens,
                            ),
                        )
                    )
        except openai.APITimeoutError as e:
            GlobalLogger.error(f"Error in LLMStream _run: {traceback.format_exc()}")
            raise APITimeoutError(retryable=retryable) from e
        except openai.APIStatusError as e:
            GlobalLogger.error(f"Error in LLMStream _run: {traceback.format_exc()}")
            raise APIStatusError(
                e.message,
                status_code=e.status_code,
                request_id=e.request_id,
                body=e.body,
            ) from e
        except Exception as e:
            GlobalLogger.error(f"Error in LLMStream _run: {traceback.format_exc()}")
            raise APIConnectionError(retryable=retryable) from e

    def _parse_choice(self, id: str, choice: StreamingChoices | None) -> llm.ChatChunk | None:
        if choice is None:
            return None

        delta = choice.delta
        if delta is None:
            return None

        if delta.tool_calls:
            for tool in delta.tool_calls:
                if not tool.function:
                    continue

                call_chunk = None
                if self._tool_call_id and tool.id and tool.index != self._tool_index:
                    call_chunk = self._try_build_function(id, choice)

                if tool.function.name:
                    self._tool_index = tool.index
                    self._tool_call_id = tool.id
                    self._fnc_name = tool.function.name
                    self._fnc_raw_arguments = tool.function.arguments or ""
                elif tool.function.arguments:
                    self._fnc_raw_arguments += tool.function.arguments  # type: ignore

                if call_chunk is not None:
                    return call_chunk

        if choice.finish_reason in ("tool_calls", "stop") and self._tool_call_id:
            # we're done with the tool calls, run the last one
            GlobalLogger.info(
                f"Attempting to build function call: name={self._fnc_name}, args={self._fnc_raw_arguments}"
            )
            return self._try_build_function(id, choice)

        return llm.ChatChunk(
            id=id,
            delta=llm.ChoiceDelta(content=delta.content, role="assistant"),
        )

    def _try_build_function(self, id: str, choice: StreamingChoices) -> llm.ChatChunk | None:
        if not self._tools:
            return None

        if self._tool_call_id is None:
            return None

        if self._fnc_name is None or self._fnc_raw_arguments is None:
            return None

        fnc_info = FunctionToolCall(
            name=self._fnc_name, arguments=self._fnc_raw_arguments, call_id=self._tool_call_id
        )

        self._tool_call_id = self._fnc_name = self._fnc_raw_arguments = None

        return llm.ChatChunk(
            id=id,
            delta=llm.ChoiceDelta(
                role="assistant",
                content=choice.delta.content,
                tool_calls=[fnc_info],
            ),
        )

    async def _hedged_stream(
        self,
        primary_model: str,
        hedge_model: str,
        **acompletion_kwargs,
    ):
        """Run two async streaming completions in parallel and yield from the
        one that produces the first token (TTFT winner).

        Parameters
        ----------
        primary_model : str
            The model originally requested by the caller.
        hedge_model : str
            The alternate model to race against.
        acompletion_kwargs : dict
            Keyword arguments forwarded to `Router.acompletion`.
        """

        async def first_chunk(model_name: str):
            """Return the first chunk and the full stream for *model_name*."""
            stream = await self._router.acompletion(
                model=model_name,
                **acompletion_kwargs,
            )
            first = await stream.__anext__()
            return model_name, first, stream

        start_time = time.perf_counter()

        # Start both requests concurrently
        tasks = [
            asyncio.create_task(first_chunk(primary_model)),
            asyncio.create_task(first_chunk(hedge_model)),
        ]

        errors: list[Exception] = []
        winner_info: tuple[str, Any, Any] | None = None  # (model_name, first_chunk, stream)

        # Wait for the first SUCCESSFUL task. Ignore tasks that finish with exceptions.
        for completed in asyncio.as_completed(tasks):
            try:
                model_name, first_token, winning_stream = await completed
                winner_info = (model_name, first_token, winning_stream)
                break  # we have a winner
            except Exception as exc:
                errors.append(exc)
                continue  # keep waiting for the next task

        # If all tasks failed, propagate the first error
        if winner_info is None:
            # Propagate a retryable error so upstream logic can attempt another try/fallback
            message = (
                f"All hedged requests failed: {[str(e) for e in errors]}"
                if errors
                else "All hedged requests failed"
            )
            raise openai.APITimeoutError(message)

        model_name, first_token, winning_stream = winner_info

        # Cancel any still-running tasks (losers)
        for t in tasks:
            if not t.done():
                t.cancel()
        # Ensure cancellations propagate; ignore their exceptions
        await asyncio.gather(*tasks, return_exceptions=True)

        ttft_ms = (time.perf_counter() - start_time) * 1000.0

        GlobalLogger.info(
            f"Hedge winner: {model_name}. TTFT={ttft_ms:.0f} ms. Other request(s) cancelled."
        )

        # Yield the first chunk immediately
        yield first_token

        # Then yield the remainder of the winning stream
        async for chunk in winning_stream:
            yield chunk


def build_llm_messages(model: Models, chat_ctx: llm.ChatContext, cache_key: Any):
    if len(chat_ctx.items) == 0:
        return []

    # Work on a copy to avoid mutating the original chat context
    items = list(chat_ctx.items)

    # Anthropic requires a user message at the beginning of the conversation
    # Bedrock which is the default for claude provider doesn't require this but Anthropic does
    if model.is_anthropic():
        first_non_system_msg_idx = -1
        for i, msg in enumerate(items):
            if msg.role != "system":
                first_non_system_msg_idx = i
                break

        if first_non_system_msg_idx == -1:
            items.append(llm.ChatMessage(role="user", content=["Hi"]))
        elif role_from_chat_item(items[0]) != "user":
            items.insert(0, llm.ChatMessage(role="user", content=["Hi"]))

    msgs = [build_llm_message(msg, cache_key, model) for msg in items]

    # Filter out system messages with empty content (Anthropic rejects empty text blocks)
    if model.is_anthropic():
        msgs = [
            msg
            for msg in msgs
            if not (msg["role"] == "system" and (not msg["content"] or len(msg["content"]) == 0))
        ]

    # Add cache control to eligible content blocks
    if model.should_enable_prompt_caching():
        for role in ("system", "assistant"):
            last_msg = next(
                (msg for msg in reversed(msgs) if msg["role"] == role and msg["content"]), None
            )
            if last_msg:
                content = last_msg["content"]
                last_block = content[-1]
                # Anthropic rejects cache_control on empty text blocks; other providers and block types don't have this restriction
                is_anthropic_empty_text = (
                    model.is_anthropic()
                    and last_block.get("type") == "text"
                    and not last_block.get("text")
                )
                if not is_anthropic_empty_text:
                    last_block[CACHE_CONTROL_KEY] = CACHE_CONTROL_VALUE

    return msgs


def build_llm_message(item: llm.ChatItem, cache_key: Any, model: Models):
    llm_msg: dict[str, Any] = {"role": role_from_chat_item(item), "content": ""}

    if isinstance(item, llm.ChatMessage):
        content: list[llm.ChatContent] = item.content

        llm_content: list[dict[str, Any]] = []
        if isinstance(content, str):
            # Skip empty text content for Anthropic (they reject empty text blocks)
            if not model.is_anthropic() or content:
                llm_content.append({"type": "text", "text": content})

        else:
            for cnt in content:
                if isinstance(cnt, str):
                    # Skip empty text content for Anthropic (they reject empty text blocks)
                    if not model.is_anthropic() or cnt:
                        llm_content.append({"type": "text", "text": cnt})
                elif isinstance(cnt, llm.ImageContent):
                    llm_content.append(build_llm_image_content(cnt, cache_key))
                elif isinstance(cnt, llm.AudioContent):
                    # Not supported for now
                    pass

        llm_msg["content"] = llm_content

    if isinstance(item, llm.FunctionCall):
        llm_msg["tool_calls"] = [
            {
                "id": item.call_id,
                "type": "function",
                "function": {
                    "name": item.name,
                    "arguments": item.arguments,
                },
            }
        ]

    if isinstance(item, llm.FunctionCallOutput):
        llm_msg["tool_call_id"] = item.call_id
        llm_msg["content"] = item.output
        llm_msg["name"] = item.name

    if llm_msg["role"] != "system":
        print("LLM MSG: ", llm_msg)
    return llm_msg


def build_llm_image_content(image: llm.ImageContent, cache_key: Any):
    if isinstance(image.image, str):  # image url
        return {
            "type": "image_url",
            "image_url": {"url": image.image, "detail": image.inference_detail},
        }
    elif isinstance(image.image, rtc.VideoFrame):  # VideoFrame
        if cache_key not in image._cache:
            # inside our internal implementation, we allow to put extra metadata to
            # each ChatImage (avoid to reencode each time we do a chatcompletion request)
            opts = utils.images.EncodeOptions()
            if image.inference_width and image.inference_height:
                opts.resize_options = utils.images.ResizeOptions(
                    width=image.inference_width,
                    height=image.inference_height,
                    strategy="scale_aspect_fit",
                )

            encoded_data = utils.images.encode(image.image, opts)
            image._cache[cache_key] = base64.b64encode(encoded_data).decode("utf-8")
        return {
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{image._cache[cache_key]}",
                "detail": image.inference_detail,
            },
        }

    raise ValueError("ChatImage must be an rtc.VideoFrame or a URL")
