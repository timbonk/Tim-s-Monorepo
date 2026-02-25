import traceback
from typing import Literal

from livekit.agents import tokenize, tts
from livekit.agents.tts import FallbackAdapter as TTSFallbackAdapter
from livekit.agents.tts.stream_adapter import StreamAdapter
from livekit.plugins import cartesia, elevenlabs, openai
from livekit.plugins.google.beta import GeminiTTS
from shared.enums import (
    get_default_tts_model,
    get_fallback_tts_provider,
    get_supported_tts_models,
    get_supported_tts_providers,
    is_tts_model_supported,
    is_tts_provider_supported,
)
from shared.utils.vault import get_secret

from agents.base.types import Identity
from logger import GlobalLogger
from voice.constants import (
    CARTESIA_DEFAULT_VOICE_ID,
    ELEVEN_LABS_DEFAULT_VOICE_ID,
    GEMINI_DEFAULT_VOICE_NAME,
    OPENAI_DEFAULT_VOICE_ID,
    ORPHEUS_DEFAULT_VOICE_ID,
)
from voice.pipeline.tts.actualize.tts import TTS as ActualizeTTS
from voice.pipeline.tts.cartesia_constants import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
)
from voice.pipeline.tts.streaming_constants import (
    DEFAULT_ELEVENLABS_VOICE_SETTINGS,
    ELEVENLABS_WS_DISABLED_LANGUAGES,
)
from voice.pipeline.voice_config import Language, VoiceAgentConfig, VoiceProvider


class TTSManager:
    TTS_FALLBACK_ORDER = [
        VoiceProvider.ELEVENLABS,
        VoiceProvider.OPENAI,
        VoiceProvider.GEMINI,
        VoiceProvider.CARTESIA,
        VoiceProvider.ORPHEUS,
        VoiceProvider.ACTUALIZE,
    ]

    def __init__(self, config: VoiceAgentConfig, identity: Identity | None):
        self.config = config
        self.identity = identity
        self.voice_settings = self.identity.voice_settings
        self.provider = self.voice_settings.voice_provider
        self.voice_id = self.voice_settings.voice_id
        self.voice_speed = self.voice_settings.voice_speed
        # maintain a reference to all instantiated TTS objects for future dynamic updates (e.g. speed changes)
        self._current_tts_instances: list[tts.TTS] = []

    def _initialize_cartesia_tts(self) -> tts.TTS | None:
        """ Helper function to initialize Cartesia TTS, returns None on failure. """
        MAX_CARTESIA_SPEED = 1.5
        MIN_CARTESIA_SPEED = 0.6
        try:
            language_code = self.config.language.get_ISO_639_1_language_code()

            if language_code not in SUPPORTED_LANGUAGES:
                GlobalLogger.info(f"Language {language_code} not supported by Cartesia, defaulting to {DEFAULT_LANGUAGE}")
                language_code = DEFAULT_LANGUAGE

            voice = self.voice_id if self.provider == VoiceProvider.CARTESIA else CARTESIA_DEFAULT_VOICE_ID
            model = self._resolve_model_for_provider(VoiceProvider.CARTESIA)
            GlobalLogger.info(
                f"Using Cartesia TTS with voice: {voice}, language: {language_code}, model: {model}"
            )

            return cartesia.TTS(
                model=model,
                voice = voice,
                language = language_code,
                sample_rate = 44100,
                speed = self._normalize_speed(self.voice_speed, (MIN_CARTESIA_SPEED, MAX_CARTESIA_SPEED))
            )

        except Exception as e:
            GlobalLogger.error(f"Cartesia TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _get_identity_model_override(self, target_provider: VoiceProvider) -> str | None:
        """
        Identity model overrides are only applicable for the selected identity provider.
        Fallback providers should use their provider defaults.
        """
        identity_model = getattr(self.identity, "voice_model", None)
        if isinstance(identity_model, str):
            identity_model = identity_model.strip()
        if not identity_model:
            return None

        if self.provider != target_provider:
            return None

        if not is_tts_model_supported(target_provider, identity_model):
            allowed_models = ", ".join(get_supported_tts_models(target_provider))
            GlobalLogger.warning(
                f"Identity voice_model '{identity_model}' is invalid for provider "
                f"'{target_provider.value}'. Allowed: [{allowed_models}]. "
                "Falling back to provider default."
            )
            return None

        return identity_model

    def _resolve_model_for_provider(self, target_provider: VoiceProvider) -> str:
        identity_override = self._get_identity_model_override(target_provider)
        if identity_override:
            GlobalLogger.info(
                f"Using identity voice_model for provider '{target_provider.value}': {identity_override}"
            )
            return identity_override

        default_model = get_default_tts_model(
            target_provider,
            language=self.config.language,
            dynamic_language=getattr(self.config, "dynamic_language", False),
        )
        GlobalLogger.info(
            f"Using default model for provider '{target_provider.value}': {default_model}"
        )
        return default_model

    def _should_disable_elevenlabs_streaming(
        self, model: str, language: Language | None = None
    ) -> tuple[bool, str]:
        """
        Centralized decision for ElevenLabs WS availability.

        WS is disabled for:
        - models that do not support ElevenLabs WS endpoints (e.g. eleven_v3)
        - languages with known degraded WS behavior
        """
        selected_language = language or self.config.language

        if model == "eleven_v3":
            return True, f"model: {model}"

        if selected_language in ELEVENLABS_WS_DISABLED_LANGUAGES:
            return True, f"language: {selected_language.value}"

        return False, ""

    def _initialize_elevenlabs_tts(self) -> tts.TTS | None:
        """ Helper function to initialize ElevenLabs TTS, returns None on failure. """
        MAX_ELEVENLABS_SPEED = 1.2
        MIN_ELEVENLABS_SPEED = 0.7  # Min speed for ElevenLabs API

        try:
            import dataclasses as _dtc
            voice_settings = _dtc.replace(
                DEFAULT_ELEVENLABS_VOICE_SETTINGS,
                speed=self._normalize_speed(self.voice_speed, (MIN_ELEVENLABS_SPEED, MAX_ELEVENLABS_SPEED)),
            )

            GlobalLogger.info("Initializing ElevenLabs TTS")
            voice_id = self.voice_id if self.provider == VoiceProvider.ELEVENLABS else ELEVEN_LABS_DEFAULT_VOICE_ID
            model = self._resolve_model_for_provider(VoiceProvider.ELEVENLABS)
            if model == "eleven_v3" and voice_settings.stability not in (0.0, 0.5, 1.0):
                voice_settings = _dtc.replace(voice_settings, stability=0.5)
                GlobalLogger.info("Adjusted ElevenLabs stability to 0.5 for eleven_v3 compatibility")

            GlobalLogger.info(
                f"Using ElevenLabs TTS with voice: {voice_id}, settings: {voice_settings}, model: {model}"
            )

            tts = elevenlabs.TTS(
                voice_id=voice_id,
                voice_settings=voice_settings,
                model=model,
            )

            disable_streaming, reason = self._should_disable_elevenlabs_streaming(model=model)
            if disable_streaming:
                GlobalLogger.info(
                    f"Disabling ElevenLabs WS streaming ({reason})"
                )
                tts.capabilities.streaming = False

            return tts

        except Exception as e:
            GlobalLogger.error(f"ElevenLabs TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_openai_tts(self) -> tts.TTS | None:
        """ Helper function to initialize OpenAI TTS, returns None on failure. """
        MAX_OPENAI_SPEED = 1.75  # Min speed really 4.0. Using 1.75 to have even distribution from 0.25 to 1.75
        MIN_OPENAI_SPEED = 0.25

        try:
            GlobalLogger.info("Initializing OpenAI TTS")
            voice = self.voice_id if self.provider == VoiceProvider.OPENAI else OPENAI_DEFAULT_VOICE_ID
            model = self._resolve_model_for_provider(VoiceProvider.OPENAI)
            GlobalLogger.info(f"Using OpenAI TTS with voice: {voice}, model: {model}")
            return openai.TTS(
                model=model,
                voice=voice,
                speed = self._normalize_speed(self.voice_speed, (MIN_OPENAI_SPEED, MAX_OPENAI_SPEED))
            )

        except Exception as e:
            GlobalLogger.error(f"OpenAI TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_orpheus_tts(self) -> tts.TTS | None:
        """ Helper function to initialize Orpheus TTS, returns None on failure. """

        #speed is not supported for Orpheus TTS as of now
        try:
            GlobalLogger.info("Initializing Orpheus TTS")
            voice = self.voice_id if self.provider == VoiceProvider.ORPHEUS else ORPHEUS_DEFAULT_VOICE_ID
            model = self._resolve_model_for_provider(VoiceProvider.ORPHEUS)
            GlobalLogger.info(f"Using Orpheus TTS with voice: {voice}, model: {model}")
            return openai.TTS(
                voice=voice,
                model=model,
                base_url = get_secret("ORPHEUS_TTS_URL"),
                api_key = get_secret("ORPHEUS_API_KEY")
            )

        except Exception as e:
            GlobalLogger.error(f"OpenAI TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_gemini_tts(self) -> tts.TTS | None:
        """Helper function to initialize Gemini TTS using official LiveKit plugin."""
        GlobalLogger.info("Initializing Gemini TTS (official plugin)")
        try:
            # Use the actual voice name directly
            voice_name = self.voice_id if self.provider == VoiceProvider.GEMINI else GEMINI_DEFAULT_VOICE_NAME
            model = self._resolve_model_for_provider(VoiceProvider.GEMINI)

            GlobalLogger.info(f"Using Gemini TTS with voice: {voice_name}, model: {model}")

            return GeminiTTS(
                model=model,
                voice_name=voice_name,
                api_key=get_secret("GEMINI_API_KEY"),
                instructions="Speak in a friendly, professional voice perfect for customer interactions. Use clear pronunciation, natural pacing, and a warm, helpful tone that builds trust."
            )

        except Exception as e:
            GlobalLogger.error(f"Gemini TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_actualize_tts(self) -> tts.TTS | None:
        """Helper to initialize Actualize/Faseeh TTS (complete-WAV endpoint)."""
        try:
            GlobalLogger.info("Initializing Actualize TTS")

            # Use a single, canonical secret name for Actualize/Faseeh in this environment.
            # With ENV=local, this resolves to AWS secret "local/ACTUALIZE_API_KEY".
            api_key = get_secret("ACTUALIZE_API_KEY")
            if not api_key:
                GlobalLogger.error("ACTUALIZE_API_KEY not found in secrets")
                return None

            # Model/voice IDs follow the same pattern as other providers.
            model_id = self._resolve_model_for_provider(VoiceProvider.ACTUALIZE)

            # Use the configured voice only when Actualize is the selected provider;
            # otherwise fall back to a known Actualize voice to avoid leaking a
            # different provider's voice_id in fallback scenarios.
            voice_id = (
                self.voice_id
                if self.provider == VoiceProvider.ACTUALIZE and self.voice_id
                else "ar-uae-female-1"
            )

            # Bias toward stability (less expressive drift)
            stability = 0.9

            return ActualizeTTS(
                api_key=api_key,
                model_id=model_id,
                voice_id=voice_id,
                stability=stability,
            )
        except Exception as e:
            GlobalLogger.error(f"Actualize TTS initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _build_tts_fallback_chain(self, preferred_provider: VoiceProvider) -> list[tts.TTS]:
        """Build ordered list of TTS instances with preferred provider first."""
        provider_init_functions = {
            VoiceProvider.ELEVENLABS: self._initialize_elevenlabs_tts,
            VoiceProvider.CARTESIA: self._initialize_cartesia_tts,
            VoiceProvider.OPENAI: self._initialize_openai_tts,
            VoiceProvider.ORPHEUS: self._initialize_orpheus_tts,
            VoiceProvider.GEMINI: self._initialize_gemini_tts,
            VoiceProvider.ACTUALIZE: self._initialize_actualize_tts,
        }

        # Use language-specific order if defined, else global fallback order
        fallback_order = get_supported_tts_providers(self.config.language) or self.TTS_FALLBACK_ORDER
        ordered = [preferred_provider] + [p for p in fallback_order if p != preferred_provider]

        tts_instances = []
        for provider in ordered:
            tts_instance = provider_init_functions.get(provider, lambda: None)()
            if tts_instance:
                tts_instances.append(
                    tts_instance
                    if tts_instance.capabilities.streaming
                    else tts.StreamAdapter(
                        tts=tts_instance,
                        sentence_tokenizer=tokenize.basic.SentenceTokenizer(),
                    )
                )

        return tts_instances

    def get_tts(self) -> tts.TTS:
        """ Returns a FallbackAdapter with appropriate TTS instances based on provider preference. """
        preferred_provider = self.provider

        # Check if the preferred provider is supported for the current language
        # If not, fall back to the first supported provider for this language
        if not is_tts_provider_supported(self.config.language, preferred_provider):
            fallback_provider = get_fallback_tts_provider(self.config.language)
            if fallback_provider:
                GlobalLogger.warning(
                    f"TTS provider '{preferred_provider.value}' is not supported for language "
                    f"'{self.config.language.value}'. Falling back to '{fallback_provider.value}'.",
                    extra={
                        "original_provider": preferred_provider.value,
                        "fallback_provider": fallback_provider.value,
                        "language": self.config.language.value,
                    }
                )
                preferred_provider = fallback_provider

        # Build the fallback chain with preferred provider first
        tts_instances = self._build_tts_fallback_chain(preferred_provider)
        if not tts_instances:
            raise RuntimeError("All TTS providers failed to initialize.")

        tts_fallback_adapter = TTSFallbackAdapter(
            tts=tts_instances,
            max_retry_per_tts=2,
        )
        tts_fallback_adapter.on("tts_availability_changed", self._on_tts_availability_changed)

        # Forward important events (metrics_collected & error) from the individual
        # provider TTS instances to the fallback adapter so that listeners attached
        # to the adapter (e.g. VoicePipeline) still receive them.
        for _child in tts_instances:
            # Forward metrics
            _child.on(
                "metrics_collected",
                lambda ev, _fa=tts_fallback_adapter: _fa.emit("metrics_collected", ev),
            )
            # Forward errors
            _child.on(
                "error",
                lambda ev, _fa=tts_fallback_adapter: _fa.emit("error", ev),
            )

        # Store instances for potential updates (e.g., language/speed changes)
        self._current_tts_instances = tts_instances
        return tts_fallback_adapter

    def _on_tts_availability_changed(self, event: tts.fallback_adapter.AvailabilityChangedEvent):
        GlobalLogger.info(f"TTS availability changed: tts: {event.tts.label}, available: {event.available}")

    def close_tts(self, tts: tts.TTS):
        if tts:
            tts.off("tts_availability_changed", self._on_tts_availability_changed)

    def _normalize_speed(self, speed: float, target_range: tuple[float, float]) -> float:
        """
        Normalize a speed value from the standard range (0.0 to 2.0) to a target range.

        Args:
            speed (float): The input speed value between 0.0 and 2.0
            target_range (Tuple[float, float]): The target range as (min, max).
                                            Use (-1.0, 1.0) for Cartesia TTS.
                                            Use (0.8, 1.2) for ElevenLabs TTS.
                                            Use (0.25, 1.75) for OpenAI TTS.

        Returns:
            float: The normalized speed value in the target range

        Examples:
            >>> normalize_speed(1.0, (-1.0, 1.0))  # Middle of range to Cartesia
            0.0
            >>> normalize_speed(0.0, (-1.0, 1.0))  # Slowest to Cartesia
            -1.0
            >>> normalize_speed(2.0, (-1.0, 1.0))  # Fastest to Cartesia
            1.0
            >>> normalize_speed(1.0, (0.7, 1.2))  # Middle of range to ElevenLabs
            0.95
            >>> normalize_speed(0.0, (0.7, 1.2))  # Slowest to ElevenLabs
            0.7
            >>> normalize_speed(2.0, (0.7, 1.2))  # Fastest to ElevenLabs
            1.2
        """
        # Ensure speed is within the valid input range
        speed = max(0.0, min(2.0, speed))

        # Source range constants
        min_source = 0.0
        max_source = 2.0

        # Target range
        min_target, max_target = target_range

        # Normalize the speed from source range to target range
        normalized_speed = min_target + ((speed - min_source) / (max_source - min_source)) * (max_target - min_target)

        return normalized_speed

    def update_speed(
        self,
        type: Literal["faster", "slower"],
    ) -> str:
        """Increase or decrease the agent's speaking speed.

        The public ``voice_speed`` exposed by :class:`VoiceSettings` is always in the
        range 0.0-2.0 (where 1.0 is the normal speed).  Each underlying TTS provider
        expects a different numeric range, therefore once the *global* speed is
        changed we need to propagate the *provider specific* value to every active
        ``tts_instance``.
        """

        # Step with which we change the speed perceived by users (0-2 scale)
        STEP = 0.5

        current_speed = self.voice_settings.voice_speed

        if type == "faster":
            # max speed is capped at 1.5
            if current_speed >= 1.2:
                return "Already speaking at the fastest speed."
            new_speed = min(1.2, current_speed + STEP/2) # speaking faster is very easily noticable
        else:  # "slower"
            if current_speed <= 0.50:
                return "Already speaking at the slowest speed."
            new_speed = max(0.50, current_speed - STEP)

        # Persist the new speed on the VoiceSettings object so that future
        # syntheses start with the updated value.
        self.voice_settings.voice_speed = new_speed
        # Keep a local cache too – this is still referenced by the init helpers.
        self.voice_speed = new_speed

        # Provider-specific speed mapping helpers
        PROVIDER_SPEED_RANGES = {
            # Cartesia TTS
            "livekit.plugins.cartesia.tts.TTS": (0.6, 1.5),
            # ElevenLabs TTS
            "livekit.plugins.elevenlabs.tts.TTS": (0.7, 1.2),
            # OpenAI TTS
            "livekit.plugins.openai.tts.TTS": (0.25, 1.75),
        }

        # Lazily import here to avoid circular imports for dataclasses
        import dataclasses

        # Update every active TTS instance
        for inst in self._current_tts_instances:
            base_inst = inst
            # Handle StreamAdapter which wraps a non-streaming TTS implementation
            if isinstance(inst, StreamAdapter):
                base_inst = inst._wrapped_tts  # type: ignore[attr-defined]

            provider_key = base_inst.__class__.__module__ + "." + base_inst.__class__.__name__

            # Skip providers that do not support dynamic speed updates (e.g. Orpheus)
            if provider_key not in PROVIDER_SPEED_RANGES:
                continue

            target_range = PROVIDER_SPEED_RANGES[provider_key]
            mapped_speed = self._normalize_speed(new_speed, target_range)

            try:
                if provider_key == "livekit.plugins.elevenlabs.tts.TTS":
                    # ElevenLabs keeps the speed inside the VoiceSettings dataclass
                    existing_vs = base_inst._opts.voice_settings  # type: ignore[attr-defined]
                    if existing_vs is None:
                        existing_vs = DEFAULT_ELEVENLABS_VOICE_SETTINGS
                    updated_vs = dataclasses.replace(existing_vs, speed=mapped_speed)

                    # extra handling for uneven voice
                    if mapped_speed <= 0.85:
                        # update stability to 1.0 to be consistent
                        updated_vs = dataclasses.replace(updated_vs, stability=1.0)
                    base_inst.update_options(voice_settings=updated_vs)
                elif provider_key == "livekit.plugins.openai.tts.TTS" or provider_key == "livekit.plugins.cartesia.tts.TTS":
                    base_inst.update_options(speed=mapped_speed)
            except Exception as e:
                GlobalLogger.error(
                    f"Failed to update speaking speed for provider '{provider_key}': {e}"
                )

        return f"Speaking speed changed to {new_speed:.2f}."

    async def update_language(self, language: str) -> str:
        """
        Update ElevenLabs TTS language/model and break current WS streams so the
        next utterance reconnects with the updated options.

        Notes:
        - aclose() stops the current stream but does not auto-reconnect. A fresh
          WS connection is established on the next TTS synthesis.
        - If you need an immediate audible switch mid-utterance, the caller
          should interrupt playback via AgentSession before synthesizing again.
        """
        try:
            new_language = Language(language)
        except ValueError:
            available = ", ".join(lang.value for lang in Language)
            return f"Invalid language '{language}'. Available languages: {available}"

        old_language = self.config.language
        self.config.language = new_language

        # Decide the target model for the new language and an optional ISO code
        # (the turbo family accepts language hints; flash usually auto-detects).
        model = self._resolve_model_for_provider(VoiceProvider.ELEVENLABS)
        iso_code = new_language.get_ISO_639_1_language_code()

        updated_instances = 0

        for inst in self._current_tts_instances:
            base_inst = inst
            if isinstance(inst, StreamAdapter):
                base_inst = inst._wrapped_tts  # type: ignore[attr-defined]

            provider_key = base_inst.__class__.__module__ + "." + base_inst.__class__.__name__
            if provider_key != "livekit.plugins.elevenlabs.tts.TTS":
                continue

            kwargs = {"model": model}
            # Only attach explicit language when the selected model supports it.
            if iso_code and "turbo" in str(model):
                kwargs["language"] = iso_code

            try:
                base_inst.update_options(**kwargs)
                updated_instances += 1

                # Close any active ElevenLabs synth streams and await completion
                # so the next utterance reconnects with updated options.
                if hasattr(base_inst, "aclose"):
                    try:
                        await base_inst.aclose()  # type: ignore[attr-defined]
                    except Exception as close_err:
                        GlobalLogger.error(f"Error closing ElevenLabs TTS stream during language switch: {close_err}")

                # Toggle WS capability based on language/model compatibility.
                try:
                    disable_streaming, reason = self._should_disable_elevenlabs_streaming(
                        model=str(model),
                        language=new_language,
                    )
                    if disable_streaming:
                        base_inst.capabilities.streaming = False  # type: ignore[attr-defined]
                        GlobalLogger.info(
                            f"ElevenLabs WS disabled after language switch ({reason})"
                        )
                    else:
                        base_inst.capabilities.streaming = True  # type: ignore[attr-defined]
                        GlobalLogger.info(
                            f"ElevenLabs WS enabled after language switch to: {new_language.value}"
                        )
                except Exception:
                    pass
            except Exception as e:
                GlobalLogger.error(f"Failed to update TTS language for ElevenLabs: {e}")

        info = f"TTS language updated from {old_language.value} to {new_language.value}."
        if updated_instances == 0:
            info += "No active ElevenLabs TTS instance to update."
        return info
