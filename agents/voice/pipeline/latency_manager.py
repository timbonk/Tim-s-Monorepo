import statistics
import time
from dataclasses import dataclass, field

import numpy as np
from livekit.agents import metrics
from pydantic import BaseModel

from logger import GlobalLogger


@dataclass
class LatencyMetrics:
    """Schema for latency metrics matching Elasticsearch mapping

    - ``llm``:     TTFT metrics
    - ``tts``:     TTFB metrics
    - ``e2e``:     End-to-end latency metrics (EOU delay + TTFT + TTFB)
    - ``startup``: Call start → first AI turn latency (ms)
    """

    llm: dict[str, float] = field(default_factory=dict)
    tts: dict[str, float] = field(default_factory=dict)
    e2e: dict[str, float] = field(default_factory=dict)
    startup: dict[str, int] = field(default_factory=dict)


class CompletedTurnRecord(BaseModel):
    """Per-turn latency record for linking to assistant messages"""

    speech_id: str
    eou_delay_ms: float
    llm_ttft_ms: float
    tts_ttfb_ms: float
    e2e_latency_ms: float


class LatencyManager:
    def __init__(self, room_name: str):
        self.room_name = room_name
        # ---------------------------------------------------------------------------------
        # Raw value storage – we keep every measurement so we can compute stats later
        # ---------------------------------------------------------------------------------
        self.llm_ttft_values: list[float] = []
        self.tts_ttfb_values: list[float] = []
        self.e2e_values: list[float] = []

        # Per-speech temporary storage so we can assemble E2E latency reliably.
        #   _speech_metrics[speech_id] = {"eou_delay": float, "ttft": float, "ttfb": float}
        self._speech_metrics: dict[str, dict[str, float]] = {}

        # Completed turn records (ordered) for linking to assistant messages
        self.completed_turn_records: list[CompletedTurnRecord] = []

        # Call start → first AI turn tracking (monotonic times and computed ms)
        self._call_start_monotonic = time.perf_counter()
        self._time_to_first_ai_turn_ms: int | None = None

        # Outbound dial → user answer tracking
        self._dial_start_monotonic = time.perf_counter()
        self._time_to_answer_ms: int | None = None

    # ---------------------------------------------------------------------
    # Startup latency (Call start → first AI turn)
    # ---------------------------------------------------------------------
    def mark_call_started(self) -> None:
        """Mark the start of the call for startup latency measurement."""
        self._call_start_monotonic = time.perf_counter()
        GlobalLogger.info("Startup latency timer started (call started)")

    def mark_first_ai_turn(self) -> None:
        """Mark the first time the agent begins speaking and compute TTFAT if possible."""
        self._time_to_first_ai_turn_ms = round(
            (time.perf_counter() - self._call_start_monotonic) * 1000
        )
        GlobalLogger.info(f"Recorded time_to_first_ai_turn_ms={self._time_to_first_ai_turn_ms}ms")

    # ---------------------------------------------------------------------
    # Outbound dial timing (Dial start → user answers)
    # ---------------------------------------------------------------------
    def mark_dial_started(self) -> None:
        """Mark when we initiate dialing the end user (outbound)."""
        self._dial_start_monotonic = time.perf_counter()
        GlobalLogger.info("Dial timer started (outbound)")

    def mark_user_answered(self) -> None:
        """Mark when the end user answered. Idempotent if called multiple times."""
        self._time_to_answer_ms = round((time.perf_counter() - self._dial_start_monotonic) * 1000)
        GlobalLogger.info(f"Recorded time_to_answer_ms={self._time_to_answer_ms}ms")

    def record_metrics(self, metrics_data: metrics.AgentMetrics):
        """Process and record various types of metrics."""
        try:
            if isinstance(metrics_data, metrics.LLMMetrics):
                self._process_llm_metrics(metrics_data)
            elif isinstance(metrics_data, metrics.EOUMetrics):
                self._process_eou_metrics(metrics_data)
            elif isinstance(metrics_data, metrics.TTSMetrics):
                self._process_tts_metrics(metrics_data)
            # Other metric types could be processed here as needed
        except Exception as e:
            GlobalLogger.error(f"Error recording metrics: {e!s}")

    # ---------------------------------------------------------------------
    # Internal helpers for per-speech correlation
    # ---------------------------------------------------------------------

    def _update_speech_metric(self, speech_id: str, key: str, value: float):
        """Record a single metric component under its speech_id and try to compute E2E."""
        entry = self._speech_metrics.setdefault(speech_id, {})
        entry[key] = value

        if all(k in entry for k in ("eou_delay", "ttft", "ttfb")):
            e2e_latency = entry["eou_delay"] + entry["ttft"] + entry["ttfb"]
            self.e2e_values.append(e2e_latency)

            # Create completed turn record for linking to assistant messages
            completed_record = CompletedTurnRecord(
                speech_id=speech_id,
                eou_delay_ms=entry["eou_delay"] * 1000,  # Convert to ms
                llm_ttft_ms=entry["ttft"] * 1000,  # Convert to ms
                tts_ttfb_ms=entry["ttfb"] * 1000,  # Convert to ms
                e2e_latency_ms=e2e_latency * 1000,  # Convert to ms
            )
            self.completed_turn_records.append(completed_record)

            GlobalLogger.info(
                f"Recorded E2E latency: {e2e_latency}s (speech_id={speech_id}, "
                f"EOU={entry['eou_delay']}s, TTFT={entry['ttft']}s, TTFB={entry['ttfb']}s)"
            )
            # Done – free memory
            del self._speech_metrics[speech_id]

    def _process_llm_metrics(self, metrics_data: metrics.LLMMetrics):
        """Extract and store LLM time to first token (ttft) information."""
        if metrics_data.cancelled:
            return

        self.llm_ttft_values.append(metrics_data.ttft)

        speech_id = getattr(metrics_data, "speech_id", None)
        if speech_id:
            self._update_speech_metric(speech_id, "ttft", metrics_data.ttft)
        else:
            GlobalLogger.warning("LLMMetrics without speech_id – cannot correlate for E2E")
        GlobalLogger.info(f"Recorded LLM ttft: {metrics_data.ttft}s")

    def _process_eou_metrics(self, metrics_data: metrics.EOUMetrics):
        """Extract EOU delay (end-of-utterance) if available."""
        try:
            delay = metrics_data.end_of_utterance_delay
            # Work-around for buggy SDKs that mistakenly copy the epoch timestamp
            # into ``end_of_utterance_delay``.  Anything greater than 30 seconds is
            # clearly not a real latency value – just log and ignore.
            if delay > 30:
                GlobalLogger.warning(
                    f"Ignoring EOU metric with implausible delay={delay}s; looks like a timestamp"
                )
                return  # do not record this bogus metric
            speech_id = getattr(metrics_data, "speech_id", None)
            if speech_id:
                self._update_speech_metric(speech_id, "eou_delay", delay)
            else:
                GlobalLogger.warning("EOU metrics without speech_id – cannot correlate for E2E")
            GlobalLogger.info(f"Recorded EOU delay: {delay}s")
        except Exception as e:
            GlobalLogger.error(f"Failed to process EOU metrics: {e}")

    def _process_tts_metrics(self, metrics_data: metrics.TTSMetrics):
        """Extract and store TTS time to first byte (ttfb) information."""
        if metrics_data.cancelled:
            return

        self.tts_ttfb_values.append(metrics_data.ttfb)

        speech_id = getattr(metrics_data, "speech_id", None)
        if speech_id:
            self._update_speech_metric(speech_id, "ttfb", metrics_data.ttfb)
        else:
            GlobalLogger.warning("TTS metrics without speech_id – cannot correlate for E2E")

        GlobalLogger.info(f"Recorded TTS ttfb: {metrics_data.ttfb}s")

    def _calculate_stats(self, values: list[float]) -> dict[str, float]:
        """Calculate average and p95 for a list of values."""
        if not values:
            return {}

        result = {}
        if len(values) > 0:
            result["avg"] = statistics.mean(values)
        if len(values) >= 1:  # Even with 1 value, p95 = that value
            result["p95"] = np.percentile(values, 95)
        return result

    def get_latency_metrics(self) -> LatencyMetrics:
        """Calculate and return average and p95 latencies for all metrics."""
        metrics_obj = LatencyMetrics()

        # LLM metrics
        if self.llm_ttft_values:
            llm_stats = self._calculate_stats(self.llm_ttft_values)
            if "avg" in llm_stats:
                metrics_obj.llm["avg_ttft"] = llm_stats["avg"]
            if "p95" in llm_stats:
                metrics_obj.llm["p95_ttft"] = llm_stats["p95"]

        # TTS metrics
        if self.tts_ttfb_values:
            tts_stats = self._calculate_stats(self.tts_ttfb_values)
            if "avg" in tts_stats:
                metrics_obj.tts["avg_ttfb"] = tts_stats["avg"]
            if "p95" in tts_stats:
                metrics_obj.tts["p95_ttfb"] = tts_stats["p95"]

        # E2E metrics
        if self.e2e_values:
            e2e_stats = self._calculate_stats(self.e2e_values)
            if "avg" in e2e_stats:
                metrics_obj.e2e["avg_e2e"] = e2e_stats["avg"]
            if "p95" in e2e_stats:
                metrics_obj.e2e["p95_e2e"] = e2e_stats["p95"]

        # Startup latency (ms)
        if self._time_to_first_ai_turn_ms is not None:
            metrics_obj.startup["time_to_first_ai_turn_ms"] = int(self._time_to_first_ai_turn_ms)
        if self._time_to_answer_ms is not None:
            metrics_obj.startup["time_to_answer_ms"] = int(self._time_to_answer_ms)

        return metrics_obj
