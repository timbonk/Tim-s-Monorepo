"""Pytest fixtures for credentials module tests.

Provides AWS Secrets Manager mocks and helper factories for testing
team-scoped secrets without hitting real AWS.
"""

from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

# =============================================================================
# AWS Secrets Manager Mocks
# =============================================================================


@pytest.fixture
def mock_aws_client():
    """Create a mock boto3 Secrets Manager client.

    Returns a MagicMock that simulates AWS Secrets Manager responses.
    Use this to customize behavior in individual tests.
    """
    client = MagicMock()

    # Generate unique ARNs based on the secret name to avoid constraint violations
    def _mock_create_secret(Name, **kwargs):
        # Name format: giga/{env}/{org_id}/{team_id}/{secret_name}
        # Generate unique ARN from the full path
        return {
            "ARN": f"arn:aws:secretsmanager:us-east-1:123456789:secret:{Name.replace('/', '-')}",
            "Name": Name,
        }

    client.create_secret.side_effect = _mock_create_secret
    client.put_secret_value.return_value = {}
    client.get_secret_value.return_value = {
        "SecretString": "test-secret-value",
    }
    client.describe_secret.return_value = {
        "ARN": "arn:aws:secretsmanager:us-east-1:123456789:secret:test-secret",
        "Name": "test-secret",
        "Tags": [],
    }
    client.tag_resource.return_value = {}

    return client


@pytest.fixture
def mock_aws_secrets_manager(mock_aws_client, monkeypatch):
    """Patch the TeamSecretsManager to use a mock AWS client.

    This patches the singleton instance used by SecretService.
    """
    from credentials.aws_manager import TeamSecretsManager

    # Create a manager instance with the mock client
    manager = TeamSecretsManager(env="test", region="us-east-1")
    manager._client = mock_aws_client

    # Patch the singleton getter
    monkeypatch.setattr("credentials.aws_manager._manager", manager)
    monkeypatch.setattr(
        "credentials.services.get_team_secrets_manager", lambda: manager
    )

    return mock_aws_client


def make_aws_error(code: str, message: str = "AWS Error") -> ClientError:
    """Helper to create a ClientError with specific error code."""
    return ClientError(
        error_response={
            "Error": {
                "Code": code,
                "Message": message,
            }
        },
        operation_name="TestOperation",
    )


@pytest.fixture
def aws_resource_exists_error():
    """Pre-built ResourceExistsException for testing."""
    return make_aws_error("ResourceExistsException", "Secret already exists")


# =============================================================================
# Secret Factory
# =============================================================================


@pytest.fixture
def make_secret(mock_aws_secrets_manager):
    """Factory to create TeamSecret instances for testing.

    Usage:
        secret = make_secret(team, name="API_KEY", value="sk-test123456")
    """
    from credentials.services import SecretService

    def _make_secret(
        team,
        name: str = "TEST_SECRET",
        value: str = "test-value-12345678",
        description: str = "Test secret",
        created_by_id: str = "user-123",
        created_by_name: str = "Test User",
    ):
        return SecretService.create_secret(
            team=team,
            name=name,
            value=value,
            description=description,
            created_by_id=created_by_id,
            created_by_name=created_by_name,
        )

    return _make_secret
