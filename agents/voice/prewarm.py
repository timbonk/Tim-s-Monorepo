from livekit.agents import JobProcess
from livekit.plugins import silero


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load(
        min_silence_duration=0.4,  # default is 0.4 seconds now
    )
