"""
Jobs service logger.

Uses the shared logging infrastructure with jobs-specific extensions.
"""

import os

from opentelemetry.instrumentation.elasticsearch import ElasticsearchInstrumentor
from shared import GlobalLoggerBase, LoggerManager, Service

# Configure logging for the jobs service
LoggerManager.configure(Service.JOBS)

# Jobs-specific: Enable LiteLLM auto-tracing
os.environ['OTEL_EXPORTER'] = "in_memory"

# Jobs-specific: Initialize Elasticsearch auto-instrumentation
ElasticsearchInstrumentor().instrument()


class GlobalLogger(GlobalLoggerBase):
    """
    Jobs service logger with context support.

    Inherits all base functionality from GlobalLoggerBase including:
    - set_context(), get_context(), clear_context()
    - context() and preserve_context() context managers
    - debug(), info(), warning(), error(), critical(), exception()
    """
    pass
