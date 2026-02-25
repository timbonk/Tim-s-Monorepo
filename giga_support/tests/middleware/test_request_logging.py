"""Tests for request logging middleware."""

import json
import pytest
from unittest.mock import MagicMock, patch

from middleware.request_logging import RequestLoggingMiddleware, CONTEXT_FIELDS


class TestRequestLoggingMiddleware:
    """Tests for RequestLoggingMiddleware."""

    def setup_method(self):
        self.middleware = RequestLoggingMiddleware(get_response=lambda r: r)

    def _make_request(self, method='POST', path='/test', body=None, content_type='application/json', query_params=None):
        """Create a mock request object."""
        request = MagicMock()
        request.method = method
        request.get_full_path.return_value = path
        request.path = path
        request.content_type = content_type
        request.META = {'QUERY_STRING': ''}
        request.GET = query_params or {}

        if body:
            request.body = json.dumps(body).encode('utf-8')
        else:
            request.body = b'{}'

        return request

    def _make_response(self, status_code=200, data=None):
        """Create a mock response object."""
        response = MagicMock()
        response.status_code = status_code
        response.data = data
        return response

    # --- Context Extraction Tests ---

    @patch('middleware.request_logging.Backend')
    def test_extracts_agent_id_from_post_body(self, mock_backend):
        """Should extract agent_id from POST request body and include in log."""
        request = self._make_request(body={'agent_id': 'agent-123', 'name': 'Test'})

        self.middleware.process_request(request)

        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['agent_id'] == 'agent-123'

    @patch('middleware.request_logging.Backend')
    def test_extracts_multiple_context_fields(self, mock_backend):
        """Should extract all known context fields from request."""
        request = self._make_request(body={
            'agent_id': 'agent-123',
            'org_id': 'org-456',
            'team_id': 'team-789',
            'irrelevant_field': 'ignored',
        })

        self.middleware.process_request(request)

        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['agent_id'] == 'agent-123'
        assert call_kwargs['response']['org_id'] == 'org-456'
        assert call_kwargs['response']['team_id'] == 'team-789'
        assert 'irrelevant_field' not in call_kwargs['response']

    @patch('middleware.request_logging.Backend')
    def test_extracts_from_query_params_for_get(self, mock_backend):
        """Should extract context fields from query params for GET requests."""
        request = self._make_request(
            method='GET',
            body=None,
            query_params={'agent_id': 'agent-from-query'}
        )

        self.middleware.process_request(request)

        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['agent_id'] == 'agent-from-query'

    @patch('middleware.request_logging.Backend')
    def test_handles_invalid_json_gracefully(self, mock_backend):
        """Should not crash on invalid JSON body."""
        request = MagicMock()
        request.method = 'POST'
        request.content_type = 'application/json'
        request.body = b'not valid json'
        request.get_full_path.return_value = '/test'
        request.path = '/test'
        request.META = {'QUERY_STRING': ''}
        request.GET = {}

        # Should not raise
        self.middleware.process_request(request)
        mock_backend.info.assert_called_once()

    @patch('middleware.request_logging.Backend')
    def test_handles_non_json_content_type(self, mock_backend):
        """Should not parse body for non-JSON content types."""
        request = self._make_request(
            body={'agent_id': 'agent-123'},
            content_type='application/x-www-form-urlencoded'
        )

        self.middleware.process_request(request)

        call_kwargs = mock_backend.info.call_args[1]
        assert 'agent_id' not in call_kwargs['response']

    @patch('middleware.request_logging.Backend')
    def test_handles_json_with_charset(self, mock_backend):
        """Should parse body for application/json with charset parameter."""
        request = self._make_request(
            body={'agent_id': 'agent-123'},
            content_type='application/json; charset=utf-8'
        )

        self.middleware.process_request(request)

        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['agent_id'] == 'agent-123'

    @patch('middleware.request_logging.Backend')
    def test_context_included_in_response_log(self, mock_backend):
        """Should include extracted context in response log."""
        request = self._make_request(body={'agent_id': 'agent-123'})
        request._start_time = 0
        response = self._make_response(status_code=200)

        self.middleware.process_request(request)

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        # Check the response log (second call to info)
        response_call = mock_backend.info.call_args_list[-1]
        assert response_call[1]['response']['agent_id'] == 'agent-123'

    def test_all_expected_context_fields_defined(self):
        """Verify expected context fields are in CONTEXT_FIELDS."""
        expected = ['agent_id', 'agent_template_id', 'org_id', 'team_id']
        for field in expected:
            assert field in CONTEXT_FIELDS, f"{field} should be in CONTEXT_FIELDS"

    # --- Response Logging Tests ---

    @patch('middleware.request_logging.Backend')
    def test_logs_successful_request_as_info(self, mock_backend):
        """Should log 2xx responses at info level."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = self._make_response(status_code=200)

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        mock_backend.info.assert_called()
        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['status'] == 200

    @patch('middleware.request_logging.Backend')
    def test_logs_client_error_as_warning(self, mock_backend):
        """Should log 4xx responses at warning level."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = self._make_response(status_code=400, data={'error': 'Bad request'})

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        mock_backend.warning.assert_called_once()
        call_kwargs = mock_backend.warning.call_args[1]
        assert call_kwargs['response']['status'] == 400
        assert call_kwargs['response']['error'] == 'Bad request'

    @patch('middleware.request_logging.Backend')
    def test_logs_server_error_as_error(self, mock_backend):
        """Should log 5xx responses at error level."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = self._make_response(status_code=500, data={'error': 'Internal error'})

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        mock_backend.error.assert_called_once()
        call_kwargs = mock_backend.error.call_args[1]
        assert call_kwargs['response']['status'] == 500
        assert call_kwargs['response']['error'] == 'Internal error'

    @patch('middleware.request_logging.Backend')
    def test_extracts_error_from_response_data(self, mock_backend):
        """Should extract 'error' field from response.data."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {'agent_id': 'agent-123'}
        response = self._make_response(
            status_code=400,
            data={'error': 'Agent is currently being modified. Please try again.'}
        )

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        call_kwargs = mock_backend.warning.call_args[1]
        assert call_kwargs['response']['error'] == 'Agent is currently being modified. Please try again.'
        assert call_kwargs['response']['agent_id'] == 'agent-123'

    @patch('middleware.request_logging.Backend')
    def test_extracts_detail_from_response_data(self, mock_backend):
        """Should extract 'detail' field (DRF standard) from response.data."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = self._make_response(status_code=403, data={'detail': 'Permission denied'})

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        call_kwargs = mock_backend.warning.call_args[1]
        assert call_kwargs['response']['error'] == 'Permission denied'

    @patch('middleware.request_logging.Backend')
    def test_no_error_field_for_success_responses(self, mock_backend):
        """Should not include error field for successful responses."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = self._make_response(status_code=200, data={'result': 'ok'})

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        call_kwargs = mock_backend.info.call_args[1]
        assert 'error' not in call_kwargs['response']

    @patch('middleware.request_logging.Backend')
    def test_handles_response_without_data(self, mock_backend):
        """Should handle responses without data attribute."""
        request = self._make_request()
        request._start_time = 0
        request._logging_context = {}
        response = MagicMock()
        response.status_code = 404
        del response.data

        with patch('middleware.request_logging.time.perf_counter', return_value=0.1):
            self.middleware.process_response(request, response)

        mock_backend.warning.assert_called_once()

    @patch('middleware.request_logging.Backend')
    def test_includes_duration_in_log(self, mock_backend):
        """Should include request duration in milliseconds."""
        request = self._make_request()
        request._start_time = 100.0
        request._logging_context = {}
        response = self._make_response(status_code=200)

        with patch('middleware.request_logging.time.perf_counter', return_value=100.05):
            self.middleware.process_response(request, response)

        call_kwargs = mock_backend.info.call_args[1]
        assert call_kwargs['response']['duration_ms'] == 50.0
