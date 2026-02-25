# Standard library imports

# LiveKit imports
from livekit.agents import NOT_GIVEN, AgentSession, llm, stt, tts, vad
from livekit.agents.voice.audio_recognition import TurnDetectionMode

# Import to trigger monkey-patch of AgentActivity -> CustomAgentActivity
import voice.pipeline.custom_agent.custom_agent_activity  # noqa: F401

# Local imports
from voice.pipeline.hallucination import HallucinationHandler


class CustomAgentSession(AgentSession):
    """
    AgentSession that stores custom settings for CustomAgentActivity.

    This is a thin wrapper that stores settings which CustomAgentActivity
    reads via getattr(). The monkey-patch in custom_agent_activity.py makes
    the SDK automatically use CustomAgentActivity instead of AgentActivity.

    Custom settings:
    - _hallucination_handler: Handler for hallucination detection
    """

    def __init__(
        self,
        *,
        vad: vad.VAD,
        stt: stt.STT,
        llm: llm.LLM,
        tts: tts.TTS | None,
        turn_detection: TurnDetectionMode = "vad",
        max_tool_steps: int = 3,
        allow_interruptions: bool = True,
        min_interruption_duration: float = 0.5,
        min_interruption_words: int = 0,
        min_endpointing_delay: float = 0.5,
        max_endpointing_delay: float = 6.0,
        # Custom settings
        hallucination_handler: HallucinationHandler | None = None,
    ) -> None:
        super().__init__(
            vad=vad,
            stt=stt,
            llm=llm,
            tts=tts if tts is not None else NOT_GIVEN,
            turn_detection=turn_detection,
            max_tool_steps=max_tool_steps,
            allow_interruptions=allow_interruptions,
            min_interruption_duration=min_interruption_duration,
            min_interruption_words=min_interruption_words,
            min_endpointing_delay=min_endpointing_delay,
            max_endpointing_delay=max_endpointing_delay,
        )

        # Store custom settings (CustomAgentActivity reads these via getattr)
        self._hallucination_handler = hallucination_handler
