from django.utils.deprecation import MiddlewareMixin
from opentelemetry import trace

class TraceIDHeaderMiddleware(MiddlewareMixin):
    """Add the current trace id to the response so the frontend can surface it.

    If a span is active for the current request, its trace id is formatted as a
    32-character hex string and returned in the ``X-Trace-ID`` response header.
    """

    def process_response(self, request, response):
        span = trace.get_current_span()
        if span is not None:
            span_ctx = span.get_span_context()
            if span_ctx and span_ctx.trace_id != 0:
                response["X-Trace-ID"] = format(span_ctx.trace_id, "032x")
        return response 