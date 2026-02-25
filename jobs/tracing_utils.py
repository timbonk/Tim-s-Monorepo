"""
Tracing utilities for all jobs.

Provides decorators and utilities for OpenTelemetry tracing across the entire jobs service.

Example usage:
    from tracing_utils import trace_function, add_span_attributes

    @trace_function(span_name="my_job")
    async def my_modal_function():
        add_span_attributes(job_type="background", priority="high")
        # your logic here

See docs/TRACING_GUIDE.md for full documentation.
"""

import asyncio
import functools
from typing import Any, Callable, Optional

try:
    import modal
except ImportError:
    modal = None

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# Get tracer for jobs service
tracer = trace.get_tracer(__name__)


def trace_function(
    span_name: Optional[str] = None,
    attributes: Optional[dict[str, Any]] = None,
    record_exception: bool = True,
):
    """
    Decorator to automatically trace a function with OpenTelemetry.

    Args:
        span_name: Name of the span. If None, uses function name.
        attributes: Additional attributes to add to the span.
        record_exception: Whether to record exceptions in the span.

    Example:
        @trace_function(span_name="custom_operation", attributes={"operation": "process"})
        async def my_function():
            # function body
            pass
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            name = span_name or func.__name__
            span_attributes = attributes or {}

            with tracer.start_as_current_span(name, attributes=span_attributes) as span:
                try:
                    result = await func(*args, **kwargs)
                    span.set_status(Status(StatusCode.OK))
                    return result
                except Exception as e:
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    if record_exception:
                        span.record_exception(e)
                    raise

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            name = span_name or func.__name__
            span_attributes = attributes or {}

            with tracer.start_as_current_span(name, attributes=span_attributes) as span:
                try:
                    result = func(*args, **kwargs)
                    span.set_status(Status(StatusCode.OK))
                    return result
                except Exception as e:
                    span.set_status(Status(StatusCode.ERROR, str(e)))
                    if record_exception:
                        span.record_exception(e)
                    raise

        # Return appropriate wrapper based on whether function is async
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def get_current_span():
    """Get the current active span."""
    return trace.get_current_span()


def add_span_attributes(**attributes):
    """
    Add attributes to the current active span.

    Example:
        add_span_attributes(user_id="123", operation="fetch")
    """
    span = get_current_span()
    if span.is_recording():
        for key, value in attributes.items():
            span.set_attribute(key, value)


def get_trace_id() -> str | None:
    """
    Get the current trace ID as a hex string.

    Returns None if no active span exists.

    Use this to correlate logs with traces in SigNoz:
        GlobalLogger.set_context(trace_id=get_trace_id())

    Then query in SigNoz:
        trace_id="abc123..."
    """
    span = get_current_span()
    if span and span.get_span_context().is_valid:
        return format(span.get_span_context().trace_id, '032x')
    return None


def get_span_id() -> str | None:
    """
    Get the current span ID as a hex string.

    Returns None if no active span exists.
    """
    span = get_current_span()
    if span and span.get_span_context().is_valid:
        return format(span.get_span_context().span_id, '016x')
    return None


def get_modal_job_id() -> str | None:
    """
    Get the current Modal function call ID (job ID).

    Returns None if not running inside a Modal function.

    Use this to correlate logs with Modal jobs:
        GlobalLogger.set_context(job_id=get_modal_job_id())

    Then query in SigNoz:
        job_id="fu-abc123..."

    You can also view the job directly in Modal dashboard at:
        https://modal.com/apps/YOUR_APP/call/fu-abc123...
    """
    if modal is None:
        return None
    try:
        return modal.current_function_call_id()
    except Exception:
        # Not running inside Modal, or Modal not available
        return None
