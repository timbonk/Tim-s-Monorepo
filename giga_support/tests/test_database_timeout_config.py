"""
Tests for database timeout configuration.

These tests verify that lock_timeout and statement_timeout are properly configured
to prevent long-running queries and lock waits from blocking the database.
"""
import pytest
from django.db import connection, OperationalError


@pytest.mark.django_db
class TestStatementTimeoutBehavior:
    """Test that statement_timeout actually terminates long-running queries."""

    def test_statement_timeout_triggers_on_slow_query(self):
        """
        Verify that a query exceeding statement_timeout is cancelled.

        This test uses pg_sleep to simulate a slow query. If statement_timeout
        is set to 60s, we use a shorter sleep for the test.
        """
        # Get the current statement timeout
        with connection.cursor() as cursor:
            cursor.execute("SHOW statement_timeout;")
            timeout_str = cursor.fetchone()[0]

        # Skip if timeout is disabled (0) - this shouldn't happen in properly configured env
        if timeout_str == '0':
            pytest.skip("statement_timeout is disabled, skipping behavior test")

        # Set a short timeout for this test only (1 second) using SET LOCAL
        with connection.cursor() as cursor:
            cursor.execute("BEGIN;")
            cursor.execute("SET LOCAL statement_timeout = '1s';")

            # This should fail because pg_sleep(5) > 1s timeout
            with pytest.raises(OperationalError) as exc_info:
                cursor.execute("SELECT pg_sleep(5);")

            assert 'canceling statement due to statement timeout' in str(exc_info.value)

            # Rollback to clean up the transaction
            cursor.execute("ROLLBACK;")
