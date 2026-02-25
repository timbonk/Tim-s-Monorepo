"""
Actualize/Faseeh TTS integration (complete-WAV endpoint).

Key points:
- Provider returns a full WAV file (non-streaming), so capabilities.streaming=False.
- The pipeline can wrap this in StreamAdapter to get streaming semantics.
- Audio frames are emitted via AudioByteStream after parsing the WAV header.
"""

from __future__ import annotations

import io
import os
import wave
from dataclasses import dataclass
from typing import Any

import aiohttp
from livekit.agents import (
    APIConnectionError,
    APIConnectOptions,
    APIStatusError,
    APITimeoutError,
    tts,
)
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from livekit.agents.utils import shortuuid
from shared.utils.http_client import HTTPClientManager

from logger import GlobalLogger

ACTUALIZE_API_BASE_URL = "https://api.faseeh.ai/api/v1"


@dataclass
class _TTSOptions:
    api_key: str
    model_id: str
    voice_id: str
    stability: float
    base_url: str


class TTS(tts.TTS):
    def __init__(
        self,
        *,
        model_id: str,
        voice_id: str,
        stability: float = 0.9,
        api_key: str | None = None,
        base_url: str = ACTUALIZE_API_BASE_URL,
        http_session: aiohttp.ClientSession | None = None,
    ) -> None:
        """
        Actualize/Faseeh TTS using the complete-WAV REST endpoint.

        Non-streaming from the provider POV. LiveKit will wrap this in
        StreamAdapter if streaming semantics are required upstream.
        """
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=24000,  # will be set to the WAV header value at runtime
            num_channels=1,
        )

        actualize_api_key = (
            api_key
            or os.environ.get("ACTUALIZE_TTS_API_KEY")
            or os.environ.get("ACTUALIZE_API_KEY")
            or os.environ.get("FASEEH_API_KEY")
        )
        if not actualize_api_key:
            raise ValueError(
                "Actualize/Faseeh API key required via constructor or ACTUALIZE_API_KEY/FASEEH_API_KEY env vars"
            )

        self._opts = _TTSOptions(
            api_key=actualize_api_key,
            model_id=model_id,
            voice_id=voice_id,
            stability=stability,
            base_url=base_url.rstrip("/"),
        )
        # Optional externally-managed HTTP session.
        # - In the LiveKit worker, we normally rely on utils.http_context.http_session().
        # - In local tests or non-worker contexts, you can pass in your own
        #   aiohttp.ClientSession to avoid the "outside of a job context" error.
        self._session: aiohttp.ClientSession | None = http_session

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """
        Return an aiohttp session suitable for the current environment.

        Uses HTTPClientManager for consistent session lifecycle management.
        """
        if self._session is not None:
            return self._session

        self._session = await HTTPClientManager.get_session()
        return self._session

    def synthesize(
        self,
        text: str,
        *,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> ChunkedStream:
        return ChunkedStream(
            tts=self,
            input_text=text,
            conn_options=conn_options,
        )


class ChunkedStream(tts.ChunkedStream):
    """Call the complete-WAV endpoint and emit frames."""

    def __init__(
        self,
        *,
        tts: TTS,
        input_text: str,
        conn_options: APIConnectOptions,
    ) -> None:
        super().__init__(tts=tts, input_text=input_text, conn_options=conn_options)
        self._tts = tts

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        request_id = shortuuid()
        opts = self._tts._opts
        session = await self._tts._ensure_session()

        url = f"{opts.base_url}/text-to-speech/{opts.model_id}"
        headers = {
            "x-api-key": opts.api_key,
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "voice_id": opts.voice_id,
            "text": self._input_text,
            "stability": float(opts.stability),
            "streaming": False,
        }

        GlobalLogger.info(
            f"[Actualize TTS] Requesting audio: model={opts.model_id}, voice={opts.voice_id}, stability={opts.stability}"
        )

        try:
            async with session.post(
                url,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(
                    total=30,
                    sock_connect=self._conn_options.timeout,
                ),
            ) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    raise APIStatusError(
                        message=f"Actualize TTS error: HTTP {resp.status}",
                        status_code=resp.status,
                        request_id=request_id,
                        body=body,
                    )

                wav_bytes = await resp.read()

            # Parse WAV header + PCM data
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                n_channels = wf.getnchannels()
                sample_rate = wf.getframerate()
                pcm = wf.readframes(wf.getnframes())

            GlobalLogger.info(
                f"[Actualize TTS] Received WAV: rate={sample_rate}, channels={n_channels}, bytes={len(wav_bytes)}"
            )

            # Initialize the emitter with audio metadata
            output_emitter.initialize(
                request_id=request_id,
                sample_rate=sample_rate,
                num_channels=n_channels,
                mime_type="audio/pcm",
            )

            # Push PCM bytes directly - emitter.push() expects bytes, not AudioFrame
            output_emitter.push(pcm)

            # Signal that all audio has been pushed
            output_emitter.flush()

        except TimeoutError as e:
            GlobalLogger.error("[Actualize TTS] Timeout contacting provider")
            raise APITimeoutError() from e
        except aiohttp.ClientResponseError as e:
            GlobalLogger.error(f"[Actualize TTS] HTTP error: {e.status} {e.message}")
            raise APIStatusError(
                message=e.message,
                status_code=e.status,
                request_id=request_id,
                body=None,
            ) from e
        except APIStatusError:
            # Preserve explicit HTTP status errors so callers can inspect status_code/body
            raise
        except Exception as e:
            GlobalLogger.error(f"[Actualize TTS] Connection error: {e}")
            raise APIConnectionError(f"Actualize TTS connection error: {e}") from e
