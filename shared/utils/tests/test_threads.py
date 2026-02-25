"""
Tests for utils/threads.py
"""

import sys
import threading
from unittest.mock import MagicMock


# Mock the logger module before importing threads (it imports at module level)
sys.modules['logger'] = MagicMock()

from shared.utils.threads import run_in_thread_with_error_handling


class TestRunInThreadWithErrorHandling:
    def test_runs_function_in_background(self):
        result = {"called": False}

        def target_func(value):
            result["called"] = True
            result["value"] = value

        thread = run_in_thread_with_error_handling(target_func, value=42)
        thread.join(timeout=1)

        assert result["called"] is True
        assert result["value"] == 42

    def test_returns_thread_object(self):
        def noop():
            pass

        thread = run_in_thread_with_error_handling(noop)

        assert isinstance(thread, threading.Thread)
        thread.join(timeout=1)

    def test_thread_is_daemon(self):
        def noop():
            pass

        thread = run_in_thread_with_error_handling(noop)

        assert thread.daemon is True
        thread.join(timeout=1)

    def test_calls_error_callback_on_exception(self):
        error_result = {"called": False, "error": None}

        def failing_func():
            raise ValueError("test error")

        def on_error(e):
            error_result["called"] = True
            error_result["error"] = e

        thread = run_in_thread_with_error_handling(
            failing_func,
            callback_on_error=on_error
        )
        thread.join(timeout=1)

        assert error_result["called"] is True
        assert isinstance(error_result["error"], ValueError)
        assert str(error_result["error"]) == "test error"

    def test_passes_kwargs_to_target(self):
        result = {}

        def capture_kwargs(a, b, c):
            result["a"] = a
            result["b"] = b
            result["c"] = c

        thread = run_in_thread_with_error_handling(
            capture_kwargs,
            a=1, b=2, c=3
        )
        thread.join(timeout=1)

        assert result == {"a": 1, "b": 2, "c": 3}

    def test_no_error_callback_still_handles_exception(self):
        def failing_func():
            raise RuntimeError("boom")

        # Should not raise, even without error callback
        thread = run_in_thread_with_error_handling(failing_func)
        thread.join(timeout=1)
        # If we get here without exception, test passes
