import traceback
from typing import Any

from livekit.agents import stt
from livekit.agents.stt import FallbackAdapter as STTFallbackAdapter
from livekit.plugins import elevenlabs, openai, silero
from livekit.plugins.deepgram.stt import STT as DeepgramSTT
from livekit.plugins.gladia import STT as GladiaSTT
from shared.enums import (
    get_fallback_stt_provider,
    get_supported_stt_providers,
    is_stt_provider_supported,
)

from logger import GlobalLogger
from voice.pipeline.stt.ink_whisper import STT as InkWhisperSTT
from voice.pipeline.voice_config import Language, TranscriptionService, VoiceAgentConfig


class STTManager:
    # Languages NOT supported by Nova-3 (fall back to Nova-2)
    NOVA_2_ONLY_LANGUAGES = {"zh"}

    # Default fallback order for STT providers
    STT_FALLBACK_ORDER = [
        TranscriptionService.DEEPGRAM,
        TranscriptionService.ELEVEN_SCRIBE,
        TranscriptionService.GPT_4O_TRANSCRIBER,
        TranscriptionService.GLADIA,
        TranscriptionService.CARTESIA,
        TranscriptionService.GPT_4O_MINI_TRANSCRIBER,
    ]

    def __init__(self, config: VoiceAgentConfig):
        self.config = config

    def _get_deepgram_model(self) -> str:
        """Select Deepgram model based on language support.

        Nova-3 is preferred for all supported languages.
        Nova-2 is used only for languages not yet supported by Nova-3 (Chinese).
        """
        lang_code = self.config.language.get_ISO_639_1_language_code()
        if lang_code in self.NOVA_2_ONLY_LANGUAGES:
            return "nova-2-general"
        return "nova-3"

    def _initialize_deepgram_stt(self) -> stt.STT | None:
        """Initialize Deepgram STT for current config language via factory."""
        return self._create_deepgram_stt(self.config.language)

    def _create_deepgram_stt(
        self,
        lang: Language,
    ) -> stt.STT | None:
        """Factory to construct a Deepgram STT for a given language."""
        try:
            GlobalLogger.info(f"Creating Deepgram STT for language {lang.value}")

            lang_code = lang.get_ISO_639_1_language_code()
            model = "nova-2-general" if lang_code in self.NOVA_2_ONLY_LANGUAGES else "nova-3"
            is_nova_3 = "nova-3" in model

            keywords: list[tuple[str, float]] = [(word.lower().strip(), 5) for word in self.config.boosted_words]
            key_terms: list[str] = self.config.boosted_words

            extra_options: dict[str, Any] = {}

            if is_nova_3 and self.config.boosted_words and lang != Language.MULTI:
                extra_options["keyterms"] = key_terms
            elif self.config.boosted_words and not is_nova_3:
                extra_options["keywords"] = keywords

            if self.config.transcription_config.zero_data_retention:
                extra_options["mip_opt_out"] = True

            return DeepgramSTT(
                model=model,
                language=lang.get_language_value(),
                smart_format=self.config.transcription_config.smart_format,
                endpointing_ms=200,
                **extra_options,
            )
        except Exception as e:
            GlobalLogger.error(f"Deepgram STT factory failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_ink_whisper_stt(self) -> stt.STT | None:
        """ Helper function to initialize Ink Whisper STT, returns None on failure. """
        try:
            GlobalLogger.info("Initializing Ink Whisper STT")
            return InkWhisperSTT(
                language=self.config.language.get_ISO_639_1_language_code() or "en"
            )

        except Exception as e:
            GlobalLogger.error(f"Ink Whisper STT initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_openai_whisper_stt(self) -> stt.STT | None:
        """ Helper function to initialize OpenAI Whisper STT, returns None on failure. """
        try:
            GlobalLogger.info("Initializing OpenAI Whisper STT")
            return openai.STT(
                model="whisper-1",
                language=self.config.language.get_ISO_639_1_language_code()
            )
        except Exception as e:
            GlobalLogger.error(f"OpenAI Whisper STT initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_gpt4o_transcribe_stt(self) -> stt.STT | None:
        """Initialize GPT-4o Transcribe STT using official LiveKit OpenAI plugin."""
        try:
            GlobalLogger.info("Initializing GPT-4o Transcribe STT (official plugin)")
            return openai.STT(
                model="gpt-4o-transcribe",
                prompt=self.config.transcription_config.prompt or "",
                language=self.config.language.get_ISO_639_1_language_code(),
                use_realtime=True,
            )
        except Exception as e:
            GlobalLogger.error(f"GPT-4o Transcribe STT initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_gpt4o_mini_transcribe_stt(self) -> stt.STT | None:
        """Initialize GPT-4o Mini Transcribe STT using official LiveKit OpenAI plugin."""
        try:
            GlobalLogger.info("Initializing GPT-4o Mini Transcribe STT (official plugin)")
            return openai.STT(
                model="gpt-4o-mini-transcribe",
                prompt=self.config.transcription_config.prompt or "",
                language=self.config.language.get_ISO_639_1_language_code(),
                use_realtime=True,
            )
        except Exception as e:
            GlobalLogger.error(f"GPT-4o Mini Transcribe STT initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_gladia_stt(self) -> stt.STT | None:
        """ Helper function to initialize Gladia STT using official LiveKit plugin. """
        try:
            current_lang_code = self.config.language.get_ISO_639_1_language_code()
            languages = ["en"]
            if current_lang_code and current_lang_code != "en":
                languages.append(current_lang_code)
            GlobalLogger.info(f"Initializing Gladia STT for languages: {languages}")
            return GladiaSTT(
                languages=languages,
            )
        except Exception as e:
            GlobalLogger.error(f"Gladia STT initialization failed: {e}, traceback: {traceback.format_exc()}")
            return None

    def _initialize_scribe_stt(self, language: Language | None = None) -> stt.STT | None:
        """Initialize ElevenLabs Scribe v2 realtime STT with dynamic language support.

        Args:
            language: Optional language override. If not provided, uses config language.
        """
        try:
            lang = language or self.config.language
            GlobalLogger.info(f"Initializing ElevenLabs Scribe v2 STT for language {lang.value}")
            language_hint = (
                None
                if lang == Language.MULTI
                else lang.get_ISO_639_1_language_code()
            )
            return elevenlabs.STT(
                language_code=language_hint,
                use_realtime=True,
            )
        except Exception as e:
            GlobalLogger.error(
                f"Scribe STT initialization failed: {e}, traceback: {traceback.format_exc()}"
            )
            return None

    def _build_stt_fallback_chain(self, preferred_service: TranscriptionService) -> list[stt.STT]:
        """Build ordered list of STT instances with preferred service first."""
        initializers = {
            TranscriptionService.DEEPGRAM: self._initialize_deepgram_stt,
            TranscriptionService.GPT_4O_TRANSCRIBER: self._initialize_gpt4o_transcribe_stt,
            TranscriptionService.GPT_4O_MINI_TRANSCRIBER: self._initialize_gpt4o_mini_transcribe_stt,
            TranscriptionService.GLADIA: self._initialize_gladia_stt,
            TranscriptionService.ELEVEN_SCRIBE: self._initialize_scribe_stt,
            TranscriptionService.CARTESIA: self._initialize_ink_whisper_stt,
        }

        # Use language-specific order if defined, else global fallback order
        fallback_order = get_supported_stt_providers(self.config.language) or self.STT_FALLBACK_ORDER
        ordered = [preferred_service] + [s for s in fallback_order if s != preferred_service]

        stt_instances = []
        for service in ordered:
            instance = initializers.get(service, lambda: None)()
            if instance:
                stt_instances.append(instance)

        return stt_instances

    def get_stt(self, vad: silero.VAD) -> stt.STT:
        """ Returns a FallbackAdapter with STT instances in fallback order based on transcription config. """
        # Configure based on the preferred transcription service
        preferred_service = self.config.transcription_config.service

        # Check if the preferred service is supported for the current language
        # If not, fall back to the first supported provider for this language
        if not is_stt_provider_supported(self.config.language, preferred_service):
            fallback_provider = get_fallback_stt_provider(self.config.language)
            if fallback_provider:
                GlobalLogger.warning(
                    f"STT provider '{preferred_service.value}' is not supported for language "
                    f"'{self.config.language.value}'. Falling back to '{fallback_provider.value}'.",
                    extra={
                        "original_provider": preferred_service.value,
                        "fallback_provider": fallback_provider.value,
                        "language": self.config.language.value,
                    }
                )
                preferred_service = fallback_provider

        # Build the fallback chain with preferred service first
        stt_instances = self._build_stt_fallback_chain(preferred_service)
        if not stt_instances:
            raise RuntimeError("All STT providers failed to initialize.")

        # Store STT instances for potential updates
        self._current_stt_instances = stt_instances

        fallback_adapter = STTFallbackAdapter(
            stt=stt_instances,
            attempt_timeout=5.0,
        )
        fallback_adapter.on("stt_availability_changed", self._on_stt_availability_changed)
        return fallback_adapter

    def _on_stt_availability_changed(self, event: stt.fallback_adapter.AvailabilityChangedEvent):
        GlobalLogger.error(f"STT availability changed: stt: {event.stt.label}, available: {event.available}")

    def close_stt(self, stt: stt.STT):
        if stt:
            stt.off("stt_availability_changed", self._on_stt_availability_changed)

    def update_language(self, language: str) -> str:
        """Update the language for STT/transcription.

        This method updates the language configuration and attempts to update
        Deepgram STT instances if they support dynamic language changes.

        Args:
            language: The language code to switch to (e.g., 'en-US', 'es', 'fr')

        Returns:
            A string message indicating the result of the language change
        """
        from voice.pipeline.voice_config import Language

        # Validate the language code
        try:
            # Convert string to Language enum
            new_language = Language(language)
        except ValueError:
            available_languages = [lang.value for lang in Language]
            return f"Invalid language '{language}'. Available languages: {', '.join(available_languages)}"

        # Update the config language
        old_language = self.config.language
        self.config.language = new_language

        # Log the language change
        GlobalLogger.info(f"STT language changed from {old_language.value} to {new_language.value}")

        # Build default options for the new language
        # Determine model based on language
        model: str = self._get_deepgram_model()
        is_nova_3: bool = "nova-3" in model

        # Prepare keywords/keyterms based on model
        keywords: list[tuple[str, float]] = [(word.lower().strip(), 5) for word in self.config.boosted_words]
        key_terms: list[str] = self.config.boosted_words

        # Build extra options dictionary
        extra_options: dict[str, Any] = {
            "language": new_language.get_language_value(),
            "model": model
        }

        # Add compatible boosting params: keyterms for Nova-3, keywords for other models.
        if is_nova_3:
            # Nova-3: set keyterms, clear keywords.
            if self.config.boosted_words and new_language != Language.MULTI:
                extra_options["keyterms"] = key_terms
            # Always clear keywords when using Nova-3 to prevent incompatibility issues
            extra_options["keywords"] = []
        else:
            # Non-Nova-3: set keywords, clear keyterms.
            if self.config.boosted_words:
                extra_options["keywords"] = keywords
            # Explicitly clear keyterms when switching away from Nova-3 so the deepgram
            # client does not send stale "keyterm" params that cause a 400 handshake error.
            extra_options["keyterms"] = []

        # Multi-language model: disable boosting.
        if new_language == Language.MULTI:
            extra_options["endpointing_ms"] = 100
            # Remove boosting params for the multi-language model.
            extra_options["keyterms"] = []
            extra_options["keywords"] = []

        # Add zero data retention if configured
        if self.config.transcription_config.zero_data_retention:
            extra_options["mip_opt_out"] = True

        # Try to update STT instances if they exist and support dynamic option updates
        updated_instances = 0
        if hasattr(self, '_current_stt_instances'):
            for stt_instance in self._current_stt_instances:
                # Check if this is a Deepgram STT instance
                if hasattr(stt_instance, 'update_options') and 'deepgram' in str(type(stt_instance)).lower():
                    try:
                        # Update Deepgram with all the default options
                        stt_instance.update_options(**extra_options)
                        updated_instances += 1
                        GlobalLogger.info(f"Updated Deepgram STT instance with options: {extra_options}")
                    except Exception as e:
                        GlobalLogger.error(f"Failed to update Deepgram STT options: {e}")

                # Cartesia Ink Whisper STT
                if hasattr(stt_instance, 'update_options') and 'ink_whisper' in str(type(stt_instance)).lower():
                    try:
                        stt_instance.update_options(
                            language=new_language.get_ISO_639_1_language_code()
                        )
                        updated_instances += 1
                        GlobalLogger.info(f"Updated Cartesia Ink Whisper STT instance with options: {extra_options}")
                    except Exception as e:
                        GlobalLogger.error(f"Failed to update Cartesia Ink Whisper STT options: {e}")

                # ElevenLabs STT - reinitialize since it doesn't support runtime language changes
                if isinstance(stt_instance, elevenlabs.STT):
                    try:
                        new_scribe_stt = self._initialize_scribe_stt(language=new_language)
                        if new_scribe_stt:
                            # Replace the old instance in the list
                            idx = self._current_stt_instances.index(stt_instance)
                            self._current_stt_instances[idx] = new_scribe_stt
                            updated_instances += 1
                            GlobalLogger.info(f"Reinitialized ElevenLabs STT with language: {new_language.get_ISO_639_1_language_code()}")
                        else:
                            GlobalLogger.error("Failed to reinitialize ElevenLabs STT - new instance is None")
                    except Exception as e:
                        GlobalLogger.error(f"Failed to reinitialize ElevenLabs STT: {e}")

        if updated_instances > 0:
            model_info = f"Using {model} model"
            if is_nova_3 and self.config.boosted_words and new_language != Language.MULTI:
                model_info += " with keyterms"
            elif self.config.boosted_words and not is_nova_3:
                model_info += " with keywords"
            return f"STT language successfully changed to {language}. {model_info}."
        else:
            return f"STT language configuration updated to {language}. Note: STT may need to be reinitialized for the change to take effect."
