"""
Simple sentence accumulator that waits for silence before yielding text.

Accumulates final transcripts and only yields when there's been enough
silence (no new transcripts for `silence_delay_ms` milliseconds).
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from logger import GlobalLogger
from translation.pipeline.stt_adapter import TranscriptResult


@dataclass
class SentenceAccumulator:
    """
    Accumulates transcripts and yields complete sentences after a silence delay.

    Args:
        silence_delay_ms: Milliseconds of silence to wait before yielding accumulated text.
                          Default 1000ms (1 second).
    """
    silence_delay_ms: int = 1000

    _buffer: list[str] = field(default_factory=list)
    _pending_task: asyncio.Task | None = field(default=None, repr=False)
    _output_queue: asyncio.Queue[str] = field(default_factory=asyncio.Queue, repr=False)
    _closed: bool = field(default=False)

    async def process_stream(
        self,
        transcript_stream: AsyncIterator[TranscriptResult],
    ) -> AsyncIterator[str]:
        """
        Process a stream of transcripts and yield accumulated sentences.

        Yields complete text only after `silence_delay_ms` milliseconds of no new transcripts.
        """

        async def consume_transcripts():
            """Consume transcripts and manage the delay timer."""
            try:
                async for transcript in transcript_stream:
                    if self._closed:
                        break

                    if transcript.is_final and transcript.text.strip():
                        # Cancel any pending flush
                        if self._pending_task and not self._pending_task.done():
                            self._pending_task.cancel()
                            with contextlib.suppress(asyncio.CancelledError):
                                await self._pending_task

                        # Add to buffer
                        self._buffer.append(transcript.text.strip())
                        GlobalLogger.info(
                            f"Accumulated transcript, buffer now: {' '.join(self._buffer)}"
                        )

                        # Start new delay timer
                        self._pending_task = asyncio.create_task(self._delayed_flush())

                    elif not transcript.is_final:
                        # Interim transcript - user still speaking, reset the timer
                        if self._pending_task and not self._pending_task.done():
                            self._pending_task.cancel()
                            with contextlib.suppress(asyncio.CancelledError):
                                await self._pending_task
                            # Restart timer if we have buffered text
                            if self._buffer:
                                self._pending_task = asyncio.create_task(self._delayed_flush())
                                GlobalLogger.info("Reset flush timer due to interim transcript")
            finally:
                # Flush any remaining buffer when stream ends
                if self._buffer:
                    await self._flush_buffer()
                await self._output_queue.put(None)  # Signal end

        # Start consumer task
        consumer_task = asyncio.create_task(consume_transcripts())

        try:
            while True:
                text = await self._output_queue.get()
                if text is None:
                    break
                yield text
        finally:
            self._closed = True
            consumer_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await consumer_task

    async def _delayed_flush(self):
        """Wait for silence_delay_ms then flush the buffer."""
        await asyncio.sleep(self.silence_delay_ms / 1000.0)
        await self._flush_buffer()

    async def _flush_buffer(self):
        """Flush accumulated text to output queue."""
        if not self._buffer:
            return

        # Atomically get and clear buffer to avoid race conditions
        text = " ".join(self._buffer)
        self._buffer.clear()

        if text:
            GlobalLogger.info(f"Flushing accumulated sentence: {text}")
            self._output_queue.put_nowait(text)  # Non-blocking to avoid cancellation issues
