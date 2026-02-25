"""Tests for accounts.views.update_memory endpoint.

Validates memory update behavior including validation and error handling.
"""

import pytest
from django.test import RequestFactory
from accounts.views import update_memory
from accounts.models import MemoryConfig, Memory
from constants import JOBS_AUTH_HEADERS
import json

# Import shared helpers from conftest
from tests.accounts.conftest import create_memory_config, create_memory


# --- Endpoint Helper ---

def call_update_memory(end_user_id: str, org_id: str, memory_config_id: str, memory_data: dict = None):
    """Helper to create request and call update_memory endpoint."""
    factory = RequestFactory()
    request_body = {
        "end_user_id": end_user_id,
        "org_id": org_id,
        "memory_config_id": memory_config_id,
    }
    if memory_data is not None:
        request_body["memory_data"] = memory_data
    
    request = factory.post(
        "/accounts/update_memory",
        data=json.dumps(request_body),
        content_type="application/json",
        HTTP_AUTHORIZATION=JOBS_AUTH_HEADERS["Authorization"],
    )
    return update_memory(request)


# --- Tests ---

@pytest.mark.django_db
def test_update_memory_returns_404_when_memory_config_not_found(org_id, clean_memory_state):
    """
    Test that update_memory returns 404 when the memory_config_id doesn't exist.
    """
    end_user_id = "test_user_404"
    # MemoryConfig uses Django's default integer auto-increment ID
    non_existent_config_id = "99999999"
    
    response = call_update_memory(
        end_user_id=end_user_id,
        org_id=org_id,
        memory_config_id=non_existent_config_id,
        memory_data={"preferred_language": "es"}
    )
    
    assert response.status_code == 404
    response_data = json.loads(response.content)
    assert "not found" in response_data["error"].lower()


@pytest.mark.django_db
def test_update_memory_returns_403_when_org_id_mismatch(org_id, clean_memory_state):
    """
    Test that update_memory returns 403 when the provided org_id doesn't match 
    the memory_config's org_id.
    """
    # Create a memory config with the fixture org_id
    schema = {
        "type": "object",
        "properties": {
            "preferred_language": {
                "type": "string",
                "description": "The preferred language for the user",
            },
        },
    }
    memory_config = create_memory_config(org_id, enabled=True, memory_config=schema)
    end_user_id = "test_user_org_mismatch"
    wrong_org_id = "wrong-org-id-12345"
    
    response = call_update_memory(
        end_user_id=end_user_id,
        org_id=wrong_org_id,  # Different from memory_config's org_id
        memory_config_id=str(memory_config.id),
        memory_data={"preferred_language": "es"}
    )
    
    assert response.status_code == 403
    response_data = json.loads(response.content)
    assert "org_id does not match" in response_data["error"]


@pytest.mark.django_db
def test_update_memory_returns_400_when_memory_data_invalid_per_schema(org_id, clean_memory_state):
    """
    Test that update_memory returns 400 when memory_data fails schema validation.
    """
    # Create a memory config with a schema that has required enum values
    strict_schema = {
        "type": "object",
        "properties": {
            "customer_tier": {
                "type": "string",
                "enum": ["bronze", "silver", "gold", "platinum"],
                "description": "Customer loyalty tier",
            },
        },
        "required": ["customer_tier"],
    }
    memory_config = create_memory_config(org_id, enabled=True, memory_config=strict_schema)
    end_user_id = "test_user_invalid"
    
    # Try to update with invalid data (wrong enum value)
    response = call_update_memory(
        end_user_id=end_user_id,
        org_id=org_id,
        memory_config_id=str(memory_config.id),
        memory_data={"customer_tier": "diamond"}  # "diamond" is not in the enum
    )
    
    assert response.status_code == 400
    response_data = json.loads(response.content)
    assert "validation failed" in response_data["error"].lower()


@pytest.mark.django_db
def test_update_memory_success(org_id, clean_memory_state):
    """
    Test that update_memory successfully creates/updates memory with valid data.
    """
    # Create a memory config with a simple schema
    schema = {
        "type": "object",
        "properties": {
            "preferred_language": {
                "type": "string",
                "description": "The preferred language for the user",
            },
            "preferred_name": {
                "type": "string",
                "description": "The preferred name to address the user",
            },
        },
    }
    memory_config = create_memory_config(org_id, enabled=True, memory_config=schema)
    end_user_id = "test_user_success"
    
    # First update - creates memory
    response = call_update_memory(
        end_user_id=end_user_id,
        org_id=org_id,
        memory_config_id=str(memory_config.id),
        memory_data={"preferred_language": "es"}
    )
    
    assert response.status_code == 200
    response_data = json.loads(response.content)
    assert response_data["message"] == "Memory created successfully"
    assert response_data["memory"]["memory_data"]["preferred_language"] == "es"
    
    # Verify memory was created in DB
    memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=memory_config).first()
    assert memory is not None
    assert memory.memory_data["preferred_language"] == "es"
    
    # Second update - updates existing memory (shallow merge)
    response = call_update_memory(
        end_user_id=end_user_id,
        org_id=org_id,
        memory_config_id=str(memory_config.id),
        memory_data={"preferred_name": "Carlos"}
    )
    
    assert response.status_code == 200
    response_data = json.loads(response.content)
    assert response_data["message"] == "Memory updated successfully"
    
    # Verify both fields are present (merged)
    memory.refresh_from_db()
    assert memory.memory_data["preferred_language"] == "es"
    assert memory.memory_data["preferred_name"] == "Carlos"
