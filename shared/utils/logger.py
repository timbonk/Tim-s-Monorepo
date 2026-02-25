"""
Shared logging infrastructure for all services.

Provides:
- LoggerManager: Singleton manager for OpenTelemetry logging setup
- GlobalLoggerBase: Base class with common logging methods

Usage:
    # At service startup (e.g., main.py or asgi.py):
    from shared.utils.logger import LoggerManager
    from shared.enums import Service

    LoggerManager.configure(Service.AGENTS)

    # In service-specific logger.py:
    from shared.utils.logger import GlobalLoggerBase, LoggerManager

    class GlobalLogger(GlobalLoggerBase):
        # Add service-specific methods here
        pass
"""

import logging
import os
import traceback
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Optional

from shared.enums import Service

# OTLP configuration - SignOz ingestion endpoint for Python gRPC exporters.
# Prefer a dedicated gRPC endpoint, but fall back to SIGNOZ_ENDPOINT for
# backwards compatibility.
OTEL_EXPORTER_OTLP_ENDPOINT = os.environ.get(
    "SIGNOZ_ENDPOINT_GRPC",
    os.environ.get("SIGNOZ_ENDPOINT", "https://ingest.us.signoz.cloud:443"),
)
OTEL_EXPORTER_OTLP_HEADERS = "signoz-access-token=0982d84b-ca92-4543-a5ad-70feaa73cef8"


def _parse_otlp_headers(header_str: str) -> Dict[str, str]:
    """Convert a comma-separated header string to a dict."""
    headers: Dict[str, str] = {}
    if not header_str:
        return headers
    for part in header_str.split(","):
        if "=" in part:
            key, value = part.split("=", 1)
            headers[key.strip()] = value.strip()
    return headers


# Loggers that are noisy at INFO level - suppress to WARNING
NOISY_LOGGERS = [
    'opentelemetry',
    'livekit',
    'hpack',
    'httpcore',
    'blib2to3',
]


class LoggerManager:
    """
    Singleton manager for OpenTelemetry logging setup.

    Follows the HTTPClientManager pattern:
    - configure() to set up before first use
    - get_logger() for lazy access
    - flush() to force export buffered logs
    """

    _logger: Optional[logging.Logger] = None
    _logger_provider: Optional[Any] = None  # LoggerProvider
    _handler: Optional[Any] = None  # LoggingHandler
    _service: Optional[Service] = None
    _configured: bool = False

    @classmethod
    def configure(
        cls,
        service: Service,
        log_level: int = logging.INFO,
        suppress_noisy_loggers: bool = True,
    ) -> None:
        """
        Initialize OpenTelemetry logging for a service.

        Should be called once at service startup (e.g., in main.py or asgi.py).

        Args:
            service: The service identifier (Service.AGENTS, Service.JOBS, etc.)
            log_level: Root logging level (default: INFO)
            suppress_noisy_loggers: Whether to suppress verbose third-party loggers
        """
        if cls._configured:
            # Already configured - just return silently
            return

        cls._service = service

        # Set OTLP environment variables
        os.environ['OTEL_EXPORTER_OTLP_ENDPOINT'] = OTEL_EXPORTER_OTLP_ENDPOINT
        os.environ['OTEL_EXPORTER_OTLP_HEADERS'] = OTEL_EXPORTER_OTLP_HEADERS

        # Configure root logger
        logging.basicConfig(level=log_level)

        # Suppress noisy third-party loggers
        if suppress_noisy_loggers:
            for logger_name in NOISY_LOGGERS:
                logging.getLogger(logger_name).setLevel(logging.WARNING)

        # Import OpenTelemetry components (deferred to avoid import order issues)
        from opentelemetry import trace
        from opentelemetry._logs import set_logger_provider
        from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
        from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
        from opentelemetry.sdk.resources import DEPLOYMENT_ENVIRONMENT, SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        # Build deployment environment string
        deployment_env = os.getenv("ENV", "dev")
        if os.getenv("ENV") == "preview":
            deployment_env = f"{os.getenv('ENV')}-{os.getenv('PORTER_PR_BRANCH')}"

        # Create OpenTelemetry resource
        resource = Resource.create({
            SERVICE_NAME: service.value,
            DEPLOYMENT_ENVIRONMENT: deployment_env,
        })

        # Set up tracing
        trace.set_tracer_provider(TracerProvider(resource=resource))

        # Add OTLP exporter for SignOz
        otlp_span_exporter = OTLPSpanExporter(
            endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
            headers=_parse_otlp_headers(OTEL_EXPORTER_OTLP_HEADERS),
        )
        trace.get_tracer_provider().add_span_processor(
            BatchSpanProcessor(otlp_span_exporter)
        )

        # Set up logging
        cls._logger_provider = LoggerProvider(resource=resource)
        set_logger_provider(cls._logger_provider)

        # Add OTLP exporter for SignOz (production monitoring)
        otlp_log_exporter = OTLPLogExporter(
            endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
            headers=_parse_otlp_headers(OTEL_EXPORTER_OTLP_HEADERS),
        )
        cls._logger_provider.add_log_record_processor(BatchLogRecordProcessor(otlp_log_exporter))
        cls._handler = LoggingHandler(level=log_level, logger_provider=cls._logger_provider)

        # Attach OTLP handler to root logger
        logging.getLogger().addHandler(cls._handler)

        # Create and configure service-specific logger
        cls._logger = logging.getLogger(service.value)
        if cls._logger.hasHandlers():
            cls._logger.handlers.clear()

        # Add console handler for local logging
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )

        # Attach both handlers
        cls._logger.addHandler(cls._handler)
        cls._logger.addHandler(console_handler)

        # Disable propagation to prevent duplicate logs
        cls._logger.propagate = False

        cls._configured = True

    @classmethod
    def get_logger(cls) -> logging.Logger:
        """
        Get the configured logger.

        Returns the service-specific logger if configured, otherwise returns
        a basic 'shared' logger as fallback.
        """
        if cls._logger is None:
            # Fallback logger if configure() wasn't called
            cls._logger = logging.getLogger('shared')
            logging.basicConfig(level=logging.INFO)
        return cls._logger

    @classmethod
    def flush(cls, timeout_millis: int = 5000) -> None:
        """
        Flush all buffered log records.

        Args:
            timeout_millis: Maximum time to wait for export (default: 5000ms)
        """
        if cls._logger_provider is not None:
            try:
                cls._logger_provider.force_flush(timeout_millis=timeout_millis)
            except Exception as e:
                cls.get_logger().warning(f"Failed to force_flush OTLP exporter: {e}")

        if cls._handler is not None:
            try:
                cls._handler.flush()
            except Exception as e:
                cls.get_logger().warning(f"Failed to flush log handler: {e}")

    @classmethod
    def is_configured(cls) -> bool:
        """Check if the logger manager has been configured."""
        return cls._configured

    @classmethod
    def reset(cls) -> None:
        """
        Reset all state.

        Primarily for testing.
        """
        cls._logger = None
        cls._logger_provider = None
        cls._handler = None
        cls._service = None
        cls._configured = False


class GlobalLoggerBase:
    """
    Base class for service-specific loggers.

    Provides common logging methods with context support.
    Services should subclass this and add service-specific methods.

    Example:
        class GlobalLogger(GlobalLoggerBase):
            @classmethod
            def flush(cls):
                LoggerManager.flush()
    """

    _context: ContextVar[dict] = ContextVar('logger_context', default={})

    # ------------------------------------------------------------------
    # Context management
    # ------------------------------------------------------------------

    @classmethod
    def set_context(cls, **kwargs) -> None:
        """
        Set context fields that will be included in all subsequent logs.

        Example:
            GlobalLogger.set_context(org_id="org_123", call_id="call_456")
        """
        current = cls._context.get().copy()
        current.update(kwargs)
        cls._context.set(current)

    @classmethod
    def get_context(cls) -> dict:
        """Get current context (for debugging)."""
        return cls._context.get().copy()

    # Standard correlation keys to include in LLM call metadata
    _LLM_METADATA_KEYS = ("call_id", "org_id", "agent_id", "conversation_id")

    @classmethod
    def get_llm_metadata(cls) -> dict:
        """
        Return the standard correlation metadata dict for LLM calls.

        Extracts call_id, org_id, agent_id, and conversation_id from the
        current logger context (only keys that are set).
        """
        ctx = cls.get_context()
        return {k: ctx[k] for k in cls._LLM_METADATA_KEYS if ctx.get(k) is not None}

    @classmethod
    def clear_context(cls) -> None:
        """Clear all context fields."""
        cls._context.set({})

    @classmethod
    @contextmanager
    def context(cls, **kwargs):
        """
        Context manager for scoped logging context with auto-cleanup.

        Example:
            with GlobalLogger.context(org_id="org_123"):
                GlobalLogger.info("Processing request")  # includes org_id
            # context is automatically restored after the block
        """
        previous = cls._context.get().copy()
        try:
            cls.set_context(**kwargs)
            yield
        finally:
            cls._context.set(previous)

    @classmethod
    @contextmanager
    def preserve_context(cls):
        """
        Preserve and restore logger context.

        Useful when calling into other code that sets its own logger context
        but is invoked in-process (e.g., internal calls between jobs).
        """
        token = cls._context.set(cls._context.get())
        try:
            yield
        finally:
            cls._context.reset(token)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_value(value: Any) -> Any:
        """Convert non-primitive types to string so OTEL accepts them."""
        if value is None:
            return None
        if isinstance(value, (bool, str, bytes, int, float)):
            return value
        return str(value)

    @classmethod
    def _merge_context(cls, extra: Optional[dict] = None) -> dict:
        """
        Merge current context with extra parameters.

        Can be overridden by subclasses for different merging strategies.
        """
        merged = cls._context.get().copy()

        if extra:
            for key, value in extra.items():
                sanitized = cls._sanitize_value(value)
                if sanitized is not None:
                    merged[f"param.{key}"] = sanitized

        # Ensure no None values
        return {k: v for k, v in merged.items() if v is not None}

    @classmethod
    def _get_logger(cls) -> logging.Logger:
        """Get the underlying logger instance."""
        return LoggerManager.get_logger()

    # ------------------------------------------------------------------
    # Logging methods
    # ------------------------------------------------------------------

    @classmethod
    def debug(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log debug messages (verbose diagnostic info)."""
        context = cls._merge_context(extra)
        cls._get_logger().debug(message, extra=context)

    @classmethod
    def info(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log info messages (normal expected events)."""
        context = cls._merge_context(extra)
        cls._get_logger().info(message, extra=context)

    @classmethod
    def warning(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log warning messages (not immediately critical but could be problematic)."""
        extra_with_tb = {**(extra or {}), "traceback": traceback.format_exc()}
        context = cls._merge_context(extra_with_tb)
        cls._get_logger().warning(message, extra=context)

    @classmethod
    def error(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log error messages (runtime errors, failures without full application failure)."""
        extra_with_tb = {**(extra or {}), "traceback": traceback.format_exc()}
        context = cls._merge_context(extra_with_tb)
        cls._get_logger().error(message, extra=context)

    @classmethod
    def critical(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log critical messages (infrastructure failures or system outages)."""
        extra_with_tb = {**(extra or {}), "traceback": traceback.format_exc()}
        context = cls._merge_context(extra_with_tb)
        cls._get_logger().critical(message, extra=context)

    @classmethod
    def exception(cls, message: str, extra: Optional[dict] = None) -> None:
        """Log exception with full traceback (use inside except blocks)."""
        context = cls._merge_context(extra)
        cls._get_logger().exception(message, extra=context)
