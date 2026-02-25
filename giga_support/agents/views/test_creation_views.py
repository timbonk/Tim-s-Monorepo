from rest_framework.decorators import api_view, permission_classes
from django.http import JsonResponse
import json
import traceback
from auth.utils import auth, get_user_org_info
from logger import Backend

from llm_forge.test_creation.main import generate_test_cases as _generate_test_cases
from agents.models import Agent

# Optional: handle BlockNote -> markdown conversion on the server
from agents.types.base_types import BlockNote


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def generate_test_cases(request):
    """Generate litmus test-cases for a given policy markdown block.

    Expected JSON body:
    {
        "block_note": { ... }  // Required – full BlockNote JSON structure for a single policy file.
    }

    Returns: Array[TestCase] – the Pydantic representation serialised to JSON.
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get("error"):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return JsonResponse({"error": "User not found"}, status=401)

        body = json.loads(request.body)

        # ------------------------------------------------------------------
        # Required fields: block_note (BlockNote JSON), optional agent_id
        # ------------------------------------------------------------------

        block_note_raw = body.get("block_note")
        if block_note_raw is None:
            return JsonResponse({"error": "'block_note' field is required."}, status=400)

        agent_id = body.get("agent_id")
        variable_store_schema = None
        if agent_id:
            try:
                agent = Agent.objects.get(id=agent_id, agent_template__org_id=user_info["org_id"])
                variable_store_schema = agent.variable_store_schema or {}
            except Agent.DoesNotExist:
                return JsonResponse({"error": f"Agent with id '{agent_id}' not found."}, status=404)

        # Validate and convert BlockNote to markdown
        if not isinstance(block_note_raw, dict):
            return JsonResponse({"error": "'block_note' must be an object representing BlockNote"}, status=400)

        try:
            block_note = BlockNote(**block_note_raw)
            policy_text: str = block_note.content_markdown.strip()
        except Exception as e:
            return JsonResponse({"error": f"Invalid block_note: {str(e)}"}, status=400)

        # Call the LLM-driven generator
        test_cases = _generate_test_cases(policy_text, variable_store_schema)

        # Serialize - model already has assignment_defaults in correct shape
        payload = [tc.model_dump(mode="json", exclude_none=True) for tc in test_cases]
        return JsonResponse({"test_cases": payload}, status=200)
    except Exception as e:
        Backend.error(f"Error generating test cases: {e}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500) 