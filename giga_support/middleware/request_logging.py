"""Middleware that logs each HTTP request and its corresponding response.

It relies on the ``Backend`` logger so all entries inherit the current
OpenTelemetry trace context and the `request_id`/`trace-id` set by
``TraceIDHeaderMiddleware``.
"""

import json
import threading
import time

from django.utils.deprecation import MiddlewareMixin
from logger import Backend


# Fields to extract from request body for logging context
CONTEXT_FIELDS = [
    'agent_id',
    'agent_template_id',
    'org_id',
    'team_id',
    'template_id',
    'version_id',
    'test_case_id',
    'suite_run_id',
]


class RequestLoggingMiddleware(MiddlewareMixin):
    """Log HTTP request/response with context extraction.

    * Request: HTTP method, path, query string, and extracted IDs (agent_id, org_id, etc.)
    * Response: status code, latency, and error message for 4xx/5xx responses.
    """

    def process_request(self, request):
        request._start_time = time.perf_counter()
        request._logging_context = self._extract_context(request)

        thread_id = threading.get_ident()
        thread_name = threading.current_thread().name

        log_data = {
            "method": request.method,
            "query": request.META.get("QUERY_STRING", ""),
            "thread_id": thread_id,
            "thread_name": thread_name,
            **request._logging_context,
        }

        Backend.info(
            f"[thread {thread_name}] HTTP {request.method} {request.get_full_path()} received",
            api=request.path,
            response=log_data,
        )

    def process_response(self, request, response):
        start = getattr(request, "_start_time", None)
        duration_ms = None
        if start is not None:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)

        thread_id = threading.get_ident()
        thread_name = threading.current_thread().name
        context = getattr(request, "_logging_context", {})

        response_data = {
            "status": response.status_code,
            "duration_ms": duration_ms,
            "thread_id": thread_id,
            "thread_name": thread_name,
            **context,
        }

        # Extract error message for 4xx/5xx responses
        if response.status_code >= 400:
            error_msg = self._extract_error_message(response)
            if error_msg:
                response_data["error"] = error_msg

        # Use warning for client errors, error for server errors
        log_msg = f"[thread {thread_name}] HTTP {request.method} {request.get_full_path()} -> {response.status_code} ({duration_ms} ms)"
        if response.status_code >= 500:
            Backend.error(log_msg, api=request.path, response=response_data)
        elif response.status_code >= 400:
            Backend.warning(log_msg, api=request.path, response=response_data)
        else:
            Backend.info(log_msg, api=request.path, response=response_data)

        return response

    def _extract_context(self, request) -> dict:
        """Extract agent_id, org_id, etc. from request body/query params."""
        context = {}

        # Parse JSON body for POST/PUT/PATCH requests
        if request.method in ['POST', 'PUT', 'PATCH']:
            data = self._parse_json_body(request)
            for field in CONTEXT_FIELDS:
                if field in data:
                    context[field] = data[field]

        # Also check query params for GET requests
        for field in CONTEXT_FIELDS:
            if request.GET.get(field):
                context[field] = request.GET[field]

        return context

    @staticmethod
    def _parse_json_body(request) -> dict:
        """Parse JSON body from request."""
        try:
            content_type = request.content_type or ''
            if content_type.startswith('application/json'):
                return json.loads(request.body.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
            pass
        return {}

    @staticmethod
    def _extract_error_message(response) -> str | None:
        """Extract error message from response body for 4xx/5xx responses."""
        if hasattr(response, 'data') and isinstance(response.data, dict):
            return response.data.get('error') or response.data.get('detail') or response.data.get('message')
        return None
