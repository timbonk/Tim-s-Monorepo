import argparse
import asyncio
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    DEFAULT_API_CONNECT_OPTIONS,
    APIConnectOptions,
    utils,
)
from livekit.agents import (
    stt as lk_stt,
)
from shared.utils.vault import Service, setup_service_secrets

from logger import GlobalLogger
from voice.pipeline.stt.stt import STTManager
from voice.pipeline.voice_config import (
    Language,
    TranscriptionConfig,
    TranscriptionService,
)

"""
Example CLI usage (requires 16 kHz mono, 16-bit PCM WAV input):
python -m voice.scripts.transcribe_wav \
  voice/scripts/call-_anonymous_eiXYzZpQMMQz-recording-16k.wav \
  --service deepgram \
  --language de \
  --show-interim
Note: after the final transcript prints, press Ctrl+C to exit — the file is
already written, but the stream stays open until you quit.
"""


@dataclass
class SimpleVoiceSttConfig:
    """Minimal config object exposing only fields STTManager uses."""

    language: Language
    boosted_words: list[str]
    transcription_config: TranscriptionConfig


def _parse_language(value: str) -> Language:
    try:
        return Language(value)
    except ValueError as exc:
        valid = ", ".join(lang.value for lang in Language)
        raise argparse.ArgumentTypeError(
            f"Invalid language '{value}'. Valid options: {valid}"
        ) from exc


def _parse_service(value: str) -> TranscriptionService:
    try:
        return TranscriptionService(value)
    except ValueError as exc:
        valid = ", ".join(s.value for s in TranscriptionService)
        raise argparse.ArgumentTypeError(
            f"Invalid transcription service '{value}'. Valid options: {valid}"
        ) from exc


def _build_config(args: argparse.Namespace) -> SimpleVoiceSttConfig:
    language = _parse_language(args.language)
    service = _parse_service(args.service)
    boosted_words: list[str] = args.boosted_word or []

    transcription_cfg = TranscriptionConfig(
        service=service,
        prompt=args.prompt,
        smart_format=not args.disable_smart_format,
        zero_data_retention=args.zero_data_retention,
    )

    return SimpleVoiceSttConfig(
        language=language,
        boosted_words=boosted_words,
        transcription_config=transcription_cfg,
    )


async def _stream_wav_to_stt(
    wav_path: Path,
    config: SimpleVoiceSttConfig,
    frame_ms: int,
    show_interim: bool,
    output_path: Path | None,
) -> None:
    """Stream a WAV into the existing STT pipeline."""
    GlobalLogger.info(
        f"Starting transcription for {wav_path} with service={config.transcription_config.service.value}, "
        f"language={config.language.value}"
    )

    stt_manager = STTManager(config)  # type: ignore[arg-type]
    fallback_stt: lk_stt.STT | None = None

    # Build only the selected provider.
    if config.transcription_config.service == TranscriptionService.DEEPGRAM:
        stt_instance = stt_manager._initialize_deepgram_stt()  # type: ignore[attr-defined]

        if stt_instance is None:
            raise RuntimeError("Failed to initialize Deepgram STT for CLI transcription.")
    else:
        # Non-Deepgram services: reuse STTManager factory and pick primary.
        fallback_stt = stt_manager.get_stt(vad=None)  # VAD unused here
        primary_stt = getattr(stt_manager, "_current_stt_instances", None)
        if isinstance(primary_stt, list) and primary_stt:
            stt_instance = primary_stt[0]
        else:
            stt_instance = fallback_stt

    # Allow a small retry budget so transient websocket drops can recover.
    conn_options = APIConnectOptions(
        max_retry=0,
        timeout=DEFAULT_API_CONNECT_OPTIONS.timeout,
    )
    stream = stt_instance.stream(conn_options=conn_options)

    async def _write_frame(frame: rtc.AudioFrame) -> None:
        write = getattr(stream, "write", None)
        if callable(write):
            result = write(frame)
            if asyncio.iscoroutine(result):
                await result
        else:
            stream._input_ch.send_nowait(frame)  # type: ignore[attr-defined]

    async def producer() -> None:
        with wave.open(str(wav_path), "rb") as wf:
            sample_rate = wf.getframerate()
            num_channels = wf.getnchannels()
            sample_width = wf.getsampwidth()

            # Live calls reach STT as 16 kHz mono PCM; enforce the same format here
            # so offline runs mimic runtime audio and reported usage.
            if sample_rate != 16000:
                raise ValueError(
                    "transcribe_wav expects a 16 kHz WAV file. "
                    "Resample with `ffmpeg -i input.wav -ar 16000 -ac 1 output.wav`."
                )

            if sample_width != 2:
                GlobalLogger.warning(
                    f"Unexpected sample width {sample_width * 8} bits; expected 16-bit PCM. "
                    "Transcription may be degraded."
                )

            samples_per_channel = int(sample_rate * frame_ms / 1000)
            if samples_per_channel <= 0:
                raise ValueError("frame_ms must be positive and non-zero")

            frame_bytes = samples_per_channel * num_channels * sample_width

            while True:
                data = wf.readframes(samples_per_channel)
                if not data:
                    break

                if len(data) < frame_bytes:
                    data = data + b"\x00" * (frame_bytes - len(data))

                samples = np.frombuffer(data, dtype=np.int16)
                samples = np.tanh(samples / 32768.0) * 32768.0
                samples = np.round(samples).astype(np.int16)

                frame = rtc.AudioFrame(
                    data=samples.tobytes(),
                    sample_rate=sample_rate,
                    samples_per_channel=samples_per_channel,
                    num_channels=num_channels,
                )

                await _write_frame(frame)

            end_input = getattr(stream, "end_input", None)
            if callable(end_input):
                end_input()
            else:
                stream._input_ch.send_nowait(stream._FlushSentinel())  # type: ignore[attr-defined]
                stream._input_ch.close()  # type: ignore[attr-defined]

    async def consumer() -> None:
        utterance_index = 0
        final_segments: list[str] = []
        error: BaseException | None = None
        try:
            async for event in stream:
                if event.type == lk_stt.SpeechEventType.INTERIM_TRANSCRIPT:
                    if not show_interim or not event.alternatives:
                        continue
                    alt = event.alternatives[0]
                    text = getattr(alt, "text", "")
                    lang = getattr(alt, "language", None)
                    conf = getattr(alt, "confidence", None)
                    if text:
                        details = []
                        if lang:
                            details.append(f"lang={lang}")
                        if conf is not None:
                            details.append(f"conf={conf:.3f}")
                        prefix = f"[INTERIM u{utterance_index}]"
                        if details:
                            prefix += " (" + ", ".join(details) + ")"
                        print(f"{prefix}: {text}")

                elif event.type == lk_stt.SpeechEventType.FINAL_TRANSCRIPT:
                    if not event.alternatives:
                        continue
                    alt = event.alternatives[0]
                    text = getattr(alt, "text", "")
                    lang = getattr(alt, "language", None)
                    conf = getattr(alt, "confidence", None)
                    if text:
                        details = []
                        if lang:
                            details.append(f"lang={lang}")
                        if conf is not None:
                            details.append(f"conf={conf:.3f}")
                        prefix = f"[FINAL u{utterance_index}]"
                        if details:
                            prefix += " (" + ", ".join(details) + ")"
                        print(f"{prefix}: {text}")
                        final_segments.append(text)
                        utterance_index += 1

                elif event.type == lk_stt.SpeechEventType.RECOGNITION_USAGE:
                    usage = getattr(event, "recognition_usage", None)
                    duration = getattr(usage, "audio_duration", None) if usage else None
                    if duration is not None:
                        GlobalLogger.info(f"Recognition usage: audio_duration={duration:.2f}s")

        except Exception as exc:
            error = exc
            GlobalLogger.error(f"Transcription stream ended with error: {exc}")
        finally:
            if fallback_stt is not None:
                stt_manager.close_stt(fallback_stt)
            stt_manager.close_stt(stt_instance)

            if final_segments:
                print("\n=== COMBINED FINAL TRANSCRIPT (may be partial) ===")
                for idx, segment in enumerate(final_segments):
                    print(f"[u{idx}] {segment}")

                dest = output_path if output_path is not None else wav_path.with_suffix(".transcript.txt")
                dest.parent.mkdir(parents=True, exist_ok=True)
                file_lines = [f"[u{idx}] {segment}" for idx, segment in enumerate(final_segments)]
                dest.write_text("\n".join(file_lines) + "\n", encoding="utf-8")
                GlobalLogger.info(f"Wrote final transcript to {dest}")

            if error is not None:
                print("\n[WARN] Provider error occurred; transcript above may be truncated.")

    try:
        await asyncio.gather(producer(), consumer())
    finally:
        try:
            await stream.aclose()
        except Exception as e:
            GlobalLogger.error(f"Error closing STT stream: {e}")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the existing voice STT pipeline "
            "against a local 16 kHz mono WAV recording so it matches the runtime audio format."
        )
    )
    parser.add_argument("input_path", help="Path to a WAV call recording.")
    parser.add_argument(
        "--language",
        default=Language.EN_US.value,
        help="Language code (VoiceAgentConfig.Language). Example: en-US, es-419.",
    )
    parser.add_argument(
        "--service",
        default=TranscriptionService.DEEPGRAM.value,
        help="Transcription service to use (deepgram, gpt-4o-transcriber, gpt-4o-mini-transcriber, gladia, cartesia).",
    )
    parser.add_argument(
        "--boosted-word",
        action="append",
        default=[],
        help="Word to boost in STT. Can be passed multiple times.",
    )
    parser.add_argument(
        "--prompt",
        default=None,
        help="Optional prompt for GPT-4o transcription services.",
    )
    parser.add_argument(
        "--disable-smart-format",
        action="store_true",
        help="Disable smart formatting in providers that support it.",
    )
    parser.add_argument(
        "--zero-data-retention",
        action="store_true",
        help="Enable zero data retention where supported (e.g. Deepgram).",
    )
    parser.add_argument(
        "--frame-ms",
        type=int,
        default=50,
        help="Frame size in milliseconds for streaming into STT (default: 50).",
    )
    parser.add_argument(
        "--show-interim",
        action="store_true",
        help="Print interim transcripts as they arrive, not just finals.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the combined transcript. Defaults to input_path with .transcript.txt",
    )
    return parser


async def _async_main(args: argparse.Namespace) -> None:
    input_path = Path(args.input_path).expanduser()
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if input_path.suffix.lower() != ".wav":
        raise ValueError("This script now expects WAV input. Please provide a 16-bit PCM WAV file.")

    config = _build_config(args)
    utils.http_context._new_session_ctx()
    try:
        await _stream_wav_to_stt(
            wav_path=input_path,
            config=config,
            frame_ms=args.frame_ms,
            show_interim=args.show_interim,
            output_path=args.output,
        )
    finally:
        await utils.http_context._close_http_ctx()


def main() -> None:
    load_dotenv(override=True)
    try:
        setup_service_secrets(Service.AGENTS)
    except Exception as exc:
        GlobalLogger.error(f"Failed to load secrets via vault: {exc}")

    parser = _build_arg_parser()
    args = parser.parse_args()
    asyncio.run(_async_main(args))


if __name__ == "__main__":
    main()
