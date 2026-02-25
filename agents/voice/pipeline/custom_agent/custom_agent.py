import json
import time
from collections import deque
from collections.abc import AsyncIterable, Callable
from typing import Any

from livekit.agents import Agent, llm
from livekit.agents.llm import RawFunctionTool
from livekit.agents.llm.chat_context import ChatMessage
from livekit.agents.llm.tool_context import get_raw_function_info
from livekit.agents.voice.agent import ModelSettings
from shared.schemas import DocumentPreview, OpenAIMessage

from agents.base.kb.kb_client import KBClient
from agents.base.rag_template import rag_template
from agents.base.types import TextDocument
from agents.scenario_classifier.classifier import classify_scenarios
from agents.scenario_classifier.types import SystemPromptConfig
from logger import GlobalLogger
from utils.message_utils import chat_ctx_to_openai_messages, update_system_prompts_in_chat_ctx
from voice.pipeline.prompts.voice_constants import VOICE_RESPONSE_SEPARATOR
from voice.pipeline.rag_pipeline.rag_pipeline import RagPipeline
from voice.pipeline.tools.dynamic_function_context import DynamicToolContext
from voice.pipeline.tts.before_tts_callback import replace_words


class CustomAgent(Agent):
    def __init__(
        self,
        instructions: str,
        chat_ctx: llm.ChatContext,
        tools: list[RawFunctionTool],
        tool_ctx: DynamicToolContext,
        rag_pipeline: RagPipeline | None,
        get_context_variables: Callable[[], dict] | None,
        emit_data_to_client: Callable[[str, str], None],
        system_prompt_config: SystemPromptConfig | None = None,
        call_id: str | None = None,
        org_id: str | None = None,
    ):
        super().__init__(instructions=instructions, chat_ctx=chat_ctx, tools=tools)
        self.tool_ctx: DynamicToolContext = tool_ctx
        self.rag_pipeline: RagPipeline | None = rag_pipeline
        self.call_id = call_id
        self.org_id = org_id
        # Sectional prompt config (optional)
        self._spc: SystemPromptConfig | None = (
            system_prompt_config if (system_prompt_config) else None
        )
        self._sectional_mode_enabled: bool = bool(self._spc and self._spc.enabled)

        # Prompt assembly caches (used only in sectional mode)
        self._scenario_by_id: dict[str, Any] = {}
        self._injected_scenarios_set: set[str] = set()
        self._injected_scenarios_order: list[str] = []
        # Track last-turn scenario IDs proposed for injection
        self._last_injected_ids: list[str] = []
        # Turn sequence and per-classification buckets for robust logging attribution
        self._turn_seq: int = 0
        self._inject_buckets: deque[tuple[int, list[str]]] = deque()
        self._base_prefix: str = ""
        self._guidelines_suffix: str = ""

        # Original template used when sectional mode is disabled
        self.original_system_prompt: str = instructions

        if self._sectional_mode_enabled:
            try:
                self._scenario_by_id = {scn.id: scn for scn in self._spc.scenarios}

                # Split base prompt to keep voice guidelines at the end
                base_prompt = self._spc.base_prompt
                if VOICE_RESPONSE_SEPARATOR in base_prompt:
                    head, tail = base_prompt.split(VOICE_RESPONSE_SEPARATOR, 1)
                    self._base_prefix = head.rstrip()
                    self._guidelines_suffix = f"{VOICE_RESPONSE_SEPARATOR}{tail}"
                else:
                    self._base_prefix = base_prompt
                    self._guidelines_suffix = ""

                # In sectional mode, prefer the SPC base for initial interpolation
                self.original_system_prompt = self._spc.base_prompt
            except Exception as e:
                GlobalLogger.error(f"[Voice-Sectional] Failed to seed sectional caches: {e}")
                # Fallback to non-sectional behavior
                self._sectional_mode_enabled = False
        self._get_context_variables: Callable[[], dict] | None = get_context_variables
        self._emit_data_to_client: Callable[[str, str], None] = emit_data_to_client

        # RAG context for current turn (injected at LLM call time, not persisted)
        self._pending_rag_context: str | None = None
        self._pending_rag_sources: list[DocumentPreview] | None = None

        # Store RAG-applied chat context for hallucination detection
        # This ensures the classifier sees exactly what the LLM saw
        self._last_llm_chat_ctx: llm.ChatContext | None = None

        # Update the system prompt in the chat context
        self._chat_ctx = update_system_prompts_in_chat_ctx(
            self._chat_ctx, self.original_system_prompt, self.context_variables
        )

    @property
    def context_variables(self) -> dict | None:
        return self._get_context_variables()

    # New before_tts_cb
    async def tts_node(
        self, text: str | AsyncIterable[str], model_settings: ModelSettings
    ) -> str | AsyncIterable[str]:
        new_text: str | AsyncIterable[str] = await replace_words(text)
        return Agent.default.tts_node(self, new_text, model_settings)

    def _compose_dynamic_prompt(self) -> str:
        """Compose base + appended scenario chunks, keeping voice guidelines last."""
        if not self._sectional_mode_enabled:
            return self.original_system_prompt

        # Gather scenarios in the order we injected
        chunks: list[str] = []
        for sid in self._injected_scenarios_order:
            scn = self._scenario_by_id.get(sid)
            if scn and scn.scenario_prompt:
                chunks.append(str(scn.scenario_prompt).strip())

        body = self._base_prefix.rstrip()
        if chunks:
            body = f"{body}\n\n{('\n\n'.join(chunks)).strip()}".rstrip()
        if self._guidelines_suffix:
            return f"{body}\n\n{self._guidelines_suffix.strip()}"
        return body

    async def llm_node(
        self, chat_ctx: llm.ChatContext, tools: list[RawFunctionTool], model_settings: ModelSettings
    ) -> AsyncIterable[llm.ChatChunk | str]:
        """Called before the LLM generates a response"""
        if not self._sectional_mode_enabled or not self._spc:
            # Legacy behavior – interpolate static template
            updated_chat_ctx: llm.ChatContext = update_system_prompts_in_chat_ctx(
                chat_ctx, self.original_system_prompt, self.context_variables
            )
            await self.update_chat_ctx(updated_chat_ctx)
            llm_chat_ctx = await self._apply_rag_context_to_chat(updated_chat_ctx)
            self._last_llm_chat_ctx = llm_chat_ctx  # Store for hallucination detection
            return Agent.default.llm_node(self, llm_chat_ctx, tools, model_settings)

        # --- Sectional mode: per-turn scenario classification + tool gating ---
        classifier_ms = None
        latest: dict = {}
        history: list[OpenAIMessage] = []
        try:
            # Use full transcript for scenario classification (parity with ChatAgent)
            history = chat_ctx_to_openai_messages(chat_ctx, max_items=None)
            t0 = time.perf_counter()
            latest = await classify_scenarios(
                cfg=self._spc,
                history=history,
                already_active_ids=self._injected_scenarios_set,
                variable_store=self.context_variables,
            )
            classifier_ms = round((time.perf_counter() - t0) * 1000, 3)

            inject_ids = latest.get("inject_ids", []) or []
            new_ids = [sid for sid in inject_ids if sid not in self._injected_scenarios_set]
            for sid in new_ids:
                self._injected_scenarios_set.add(sid)
                self._injected_scenarios_order.append(sid)
            # Persist last-turn injected ids for downstream consumers (e.g., recorder/UI)
            self._last_injected_ids = list(inject_ids)
            # Add a per-classification bucket with a monotonic turn sequence
            self._turn_seq += 1
            self._inject_buckets.append((self._turn_seq, list(inject_ids)))
        except Exception as e:
            GlobalLogger.error(f"[Voice-Sectional] Scenario classification failed: {e}")
            self._last_injected_ids = []

        # Compose dynamic system prompt, making sure voice guidelines remain last
        dynamic_prompt = self._compose_dynamic_prompt()
        updated_chat_ctx: llm.ChatContext = update_system_prompts_in_chat_ctx(
            chat_ctx, dynamic_prompt, self.context_variables
        )
        await self.update_chat_ctx(updated_chat_ctx)

        # Helper to extract the declared tool name from RawFunctionTool (shared by filtering + logging)
        def _tool_name(t: RawFunctionTool) -> str | None:
            tool_info = get_raw_function_info(t)
            if tool_info and tool_info.raw_schema:
                return tool_info.raw_schema.get("name")
            return None

        # Build allowed set using the incoming tools list by removing tools that
        # correspond exclusively to inactive scenarios. Preserve order.
        filtered_tools: list[RawFunctionTool] = tools
        try:
            scenarios = self._spc.scenarios or []
            active_ids = self._injected_scenarios_set

            # Names allowed by active scenarios
            active_names: set[str] = {
                name
                for scn in scenarios
                if scn.id in active_ids
                for name in (scn.allowed_tools or [])
            }

            # Names mentioned by scenarios that are NOT active
            inactive_names: set[str] = {
                name
                for scn in scenarios
                if scn.id not in active_ids
                for name in (scn.allowed_tools or [])
            }

            always_on = set(self._spc.always_on_tools or [])

            # Only remove tools that belong exclusively to inactive scenarios
            names_to_remove = inactive_names - always_on - active_names

            filtered_tools = [
                t for t in tools if (n := _tool_name(t)) is None or n not in names_to_remove
            ]
        except Exception as e:
            GlobalLogger.error(f"[Voice-Sectional] Tool allow-list assembly failed: {e}")
            # On error, fall back to incoming tools
            filtered_tools = tools

        # Consolidated per-turn log mirroring ChatAgent
        try:
            # Extract tool names from RawFunctionTool objects (reusing _tool_name)
            tool_names: list[str] = [n for t in filtered_tools if (n := _tool_name(t))]
            transcript_str = OpenAIMessage.get_conv_history_str(history[-12:] if history else [])
            GlobalLogger.info(
                "[VoiceAgent] Turn",
                extra={
                    "inject_ids": self._last_injected_ids,
                    "injected_order": self._injected_scenarios_order,
                    "tools": tool_names,
                    "prompt_len": len(dynamic_prompt or ""),
                    "transcript_len": len(transcript_str or ""),
                    "classifier_ms": classifier_ms,
                    "prompt": dynamic_prompt,
                    "transcript": transcript_str,
                },
            )
        except Exception as e:
            GlobalLogger.error(f"[Voice-Sectional] Logging failed: {e}")

        llm_chat_ctx = await self._apply_rag_context_to_chat(updated_chat_ctx)
        self._last_llm_chat_ctx = llm_chat_ctx  # Store for hallucination detection
        return Agent.default.llm_node(self, llm_chat_ctx, filtered_tools, model_settings)

    async def _apply_rag_context_to_chat(self, chat_ctx: llm.ChatContext) -> llm.ChatContext:
        """Inject RAG context into user messages within the sliding window for the LLM call.

        - Current turn: uses _pending_rag_context (already formatted)
        - Historical turns: fetches docs by ID from assistant.extra["source_doc_ids"]

        Note: _pending_rag_context is preserved for tool follow-ups in the same turn.
        """
        if not self.rag_pipeline or not self._pending_rag_context:
            return chat_ctx

        rag_config = self.rag_pipeline.rag_config
        window_size = rag_config.rag_context_window if rag_config else 0

        updated_chat_ctx = chat_ctx.copy()
        items = updated_chat_ctx.items

        # Find user messages in window (current + window_size historical)
        user_indices: list[int] = []
        for i in range(len(items) - 1, -1, -1):
            if isinstance(items[i], llm.ChatMessage) and items[i].role == "user":
                if items[i].extra.get("is_correction_prompt"):
                    continue
                user_indices.append(i)
                if len(user_indices) > window_size:
                    break
        user_indices.reverse()

        if not user_indices:
            return updated_chat_ctx

        current_idx = user_indices[-1]
        historical_indices = user_indices[:-1]

        # Fetch historical docs if needed
        doc_map: dict[str, TextDocument] = {}
        idx_to_doc_ids: dict[int, list[str]] = {}

        if historical_indices:
            all_doc_ids: list[str] = []
            for idx in historical_indices:
                doc_ids = self._get_assistant_sources_after(items, idx)
                idx_to_doc_ids[idx] = doc_ids
                all_doc_ids.extend(doc_ids)

            if all_doc_ids:
                try:
                    docs = await KBClient.get_documents_by_ids(self.org_id, list(set(all_doc_ids)))
                    doc_map = {d.id: d for d in docs}
                except Exception as e:
                    GlobalLogger.error(f"Failed to fetch historical RAG docs: {e}")

        # Inject RAG into user messages
        for idx in user_indices:
            item = items[idx]
            modified = item.model_copy(deep=True)

            if idx == current_idx:
                modified.content = [self._pending_rag_context]
            elif idx in idx_to_doc_ids:
                turn_docs = [doc_map[did] for did in idx_to_doc_ids[idx] if did in doc_map]
                if turn_docs:
                    context = self.rag_pipeline._format_context(turn_docs)
                    modified.content = [
                        rag_template.format(latest_query=item.text_content, context=context)
                    ]

            updated_chat_ctx.items[idx] = modified

        return updated_chat_ctx

    def _get_assistant_sources_after(self, items: list[Any], user_idx: int) -> list[str]:
        """Get source_doc_ids from the assistant message following a user message."""
        for j in range(user_idx + 1, len(items)):
            item = items[j]
            if isinstance(item, llm.ChatMessage):
                if item.role == "user":
                    break
                if item.role == "assistant":
                    doc_ids = item.extra.get("source_doc_ids", [])
                    if doc_ids:
                        return doc_ids
        return []

    def latest_turn_seq(self) -> int:
        """Return the latest classification turn sequence (0 if none yet)."""
        return self._turn_seq

    def drain_inject_ids_upto(self, seq: int | None) -> list[str] | None:
        """Drain and merge all buckets with turn sequence <= seq.

        Uses a simple FIFO pop-left loop; preserves first-seen order across buckets.
        Returns None if nothing to drain or if seq is None.
        """
        if seq is None or not self._inject_buckets:
            return None
        drained: list[str] = []
        while self._inject_buckets and self._inject_buckets[0][0] <= seq:
            _, ids = self._inject_buckets.popleft()
            drained.extend(ids)
        # Deduplicate while preserving first-seen order and drop falsy values
        merged = list(dict.fromkeys([sid for sid in drained if sid]))
        return merged or None

    async def on_user_turn_completed(
        self,
        turn_ctx: llm.ChatContext,
        new_message: llm.ChatMessage,
    ) -> None:
        """
        Update the chat context before sending it to the LLM here.
        """
        # Clear any stale RAG context from previous turn before fetching new
        # This prevents edge cases where old RAG context could leak into a new turn
        self._pending_rag_context = None
        self._pending_rag_sources = None

        # merge all the previous user messages into one
        new_turn_ctx = turn_ctx.copy()
        new_turn_ctx = self.strip_and_format_messages(new_turn_ctx)

        # Merge consecutive user messages into one
        final_text_content: str = ""
        i = len(new_turn_ctx.items) - 1
        while (
            i >= 0
            and isinstance(new_turn_ctx.items[i], llm.ChatMessage)
            and new_turn_ctx.items[i].role == "user"
        ):
            final_text_content = new_turn_ctx.items[i].text_content + " " + final_text_content
            i -= 1

        final_turn_ctx = llm.ChatContext.empty()
        for item in new_turn_ctx.items[: i + 1]:
            final_turn_ctx._items.append(item)

        new_message.content = [final_text_content + " " + new_message.text_content]

        rag_message: llm.ChatMessage = await self._handle_rag_context(final_turn_ctx, new_message)
        self._pending_rag_context = rag_message.text_content
        if self.rag_pipeline:
            self._pending_rag_sources = self.rag_pipeline.latest_rag_doc_previews

        # Why we mutate `turn_ctx` too (not just `self._chat_ctx`):
        # 1) LiveKit passes a snapshot context into this callback as `turn_ctx`.
        # 2) After callback returns, SDK reuses that same object and inserts
        #    `new_message` before LLM generation.
        # 3) If `turn_ctx` still contains the old trailing raw user message, LLM
        #    input becomes [old raw user, new user], and only the new one gets RAG.
        #    Result: duplicate user messages in one turn (raw + RAG).
        # Keep snapshot and agent context aligned by copying pruned items back.
        turn_ctx.items = list(final_turn_ctx.items)

        await self.update_chat_ctx(final_turn_ctx)

    def consume_pending_rag_sources(self) -> list[DocumentPreview]:
        """Return pending RAG sources for the current turn and clear the cache."""
        sources = self._pending_rag_sources or []
        self._pending_rag_sources = None
        return sources

    async def _handle_dtmf_input(self, new_message: llm.ChatMessage) -> llm.ChatMessage:
        # Note: Only ChatMessage type has .role, .text_content, and .content fields

        # Handle all the system tool modifications here
        if new_message.role == "user":
            modified_user_message: str = await self.tool_ctx.get_modified_user_message(
                new_message.text_content
            )
            GlobalLogger.info(
                f"Last user message: {new_message.text_content} and after modification: {modified_user_message}"
            )
            new_message.content = [modified_user_message]

        return new_message

    def strip_and_format_messages(self, turn_ctx: llm.ChatContext) -> llm.ChatContext:
        """
        Remove all assistant messages from the chat context that are just empty strings.
        """
        new_turn_ctx: llm.ChatContext = llm.ChatContext.empty()
        for item in turn_ctx.items:
            # Remove empty assistant messages
            if (
                isinstance(item, llm.ChatMessage)
                and item.role == "assistant"
                and not item.text_content
            ):
                continue

            # The system prompt starts out as a string which should not happen
            if isinstance(item, llm.ChatMessage) and isinstance(item.content, str):
                item.content = [item.content]

            new_turn_ctx._items.append(item)

        # Remove duplicate user messages
        final_new_turn_ctx: llm.ChatContext = llm.ChatContext.empty()
        for i, item in enumerate(new_turn_ctx.items):
            # If there are more messages and the next message is a user message
            if isinstance(item, llm.ChatMessage) and item.role == "user":
                if (
                    i + 1 < len(new_turn_ctx.items)
                    and isinstance(new_turn_ctx.items[i + 1], llm.ChatMessage)
                    and new_turn_ctx.items[i + 1].role == "user"
                ):
                    # If the next message starts with the current message (is a duplicate), skip the current message
                    if item.text_content and new_turn_ctx.items[i + 1].text_content.startswith(
                        item.text_content
                    ):
                        # since we are clubbing both the messages, update created_at for the message which might stay in context
                        new_turn_ctx.items[i + 1].created_at = item.created_at
                        continue

            final_new_turn_ctx._items.append(item)

        return final_new_turn_ctx

    async def _handle_rag_context(
        self,
        turn_ctx: llm.ChatContext,
        new_message: llm.ChatMessage,
    ) -> llm.ChatMessage:
        if not self.rag_pipeline:
            return new_message

        # Create chat context copy for RAG query
        turn_ctx_copy: llm.ChatContext = turn_ctx.copy()
        turn_ctx_copy.add_message(role="user", content=new_message.text_content)

        rag_context: str = await self.rag_pipeline.get_rag_context(turn_ctx_copy)
        if rag_context and isinstance(new_message, ChatMessage):
            rag_context = rag_template.format(
                latest_query=new_message.text_content, context=rag_context
            )
        else:
            # No RAG context found, use plain user message
            rag_context = new_message.text_content

        # Send the rag context to client
        data: str = json.dumps(
            [preview.model_dump() for preview in self.rag_pipeline.latest_rag_doc_previews]
        )
        self._emit_data_to_client(data=data, topic="rag_context")
        GlobalLogger.info(
            f"RAG data to the LLM: {' '.join([preview.source for preview in self.rag_pipeline.latest_rag_doc_previews])}"
        )

        return ChatMessage(role="user", content=[rag_context])
