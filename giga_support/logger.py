"""
Giga Support service logger.

Uses the shared logging infrastructure with giga_support-specific extensions.
"""

import logging
import traceback
from typing import Any, Optional

from shared import GlobalLoggerBase, LoggerManager, Service

# Configure logging for the giga_support service
# Use DEBUG level for Django development
LoggerManager.configure(Service.GIGA_SUPPORT, log_level=logging.DEBUG)


class Backend(GlobalLoggerBase):
    """
    Giga Support service logger with context support.

    Extends GlobalLoggerBase with giga_support-specific API:
    - Uses api/response parameters instead of extra dict
    - Maintains backward compatibility with existing call sites
    """

    # Override to use 'backend' logger name for backward compatibility
    @classmethod
    def _get_logger(cls) -> logging.Logger:
        return logging.getLogger('backend')

    @staticmethod
    def _sanitize_value(value: Any) -> Any:
        """Convert non-primitive types to string so OTEL accepts them."""
        if isinstance(value, (dict, list, tuple, set)):
            return str(value)
        return value

    @classmethod
    def _build_extra(cls, api: Optional[str] = None, response: Any = None) -> dict:
        """Build extra dict from context and api/response parameters."""
        extra = cls._context.get().copy()
        if api is not None:
            extra["api"] = api
        if response is not None:
            extra["response"] = response
        return {k: cls._sanitize_value(v) for k, v in extra.items()}

    # ------------------------------------------------------------------
    # Override logging methods with api/response signature
    # ------------------------------------------------------------------

    @classmethod
    def debug(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log debug messages."""
        extra = cls._build_extra(api, response)
        cls._get_logger().debug(message, extra=extra)

    @classmethod
    def info(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log info messages."""
        extra = cls._build_extra(api, response)
        cls._get_logger().info(message, extra=extra)

    @classmethod
    def warning(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log warning messages."""
        extra = cls._build_extra(api, response)
        extra["traceback"] = traceback.format_exc()
        cls._get_logger().warning(message, extra=extra)

    @classmethod
    def error(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log error messages."""
        extra = cls._build_extra(api, response)
        extra["traceback"] = traceback.format_exc()
        cls._get_logger().error(message, extra=extra)

    @classmethod
    def critical(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log critical messages."""
        extra = cls._build_extra(api, response)
        extra["traceback"] = traceback.format_exc()
        cls._get_logger().critical(message, extra=extra)

    @classmethod
    def exception(cls, message: str, api: Optional[str] = None, response: Any = None) -> None:
        """Log exception with full traceback (use inside except blocks)."""
        extra = cls._build_extra(api, response)
        cls._get_logger().exception(message, extra=extra)


def fatal_alert_decorator(customer_message: str = "An Unknown error has occurred"):
    """
    Decorator that logs and re-raises any exceptions from the wrapped function.

    Args:
        customer_message: Message to include in the log for customer-facing context.
    """
    def decorator(function):
        def wrapper(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except Exception as e:
                Backend.warning(
                    f"Fatal error in function {function.__name__}: args: {str(args)}, kwargs: {str(kwargs)}. "
                    f"Message: {customer_message}. Full exception details: {str(e)}. Stack Trace: {str(traceback.format_exc())}",
                    api=function.__name__,
                    response={'error': str(e)}
                )
                raise
        return wrapper
    return decorator
