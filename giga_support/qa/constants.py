"""
Constants for QA-related functionality
"""

# High latency filter script
# Used to identify voice tickets where LLM + TTS latency exceeds threshold
HIGH_LATENCY_SCRIPT = {
    "lang": "painless",
    "source": """
        double llm = 0.0;
        double tts = 0.0;

        if (doc.containsKey('call_quality_metrics.llm.avg_ttft') &&
            doc['call_quality_metrics.llm.avg_ttft'].size() > 0) {
            llm = doc['call_quality_metrics.llm.avg_ttft'].value;
        }

        if (doc.containsKey('call_quality_metrics.tts.avg_ttfb') &&
            doc['call_quality_metrics.tts.avg_ttfb'].size() > 0) {
            tts = doc['call_quality_metrics.tts.avg_ttfb'].value;
        }

        return (llm + tts) > 2.0;
    """
}
