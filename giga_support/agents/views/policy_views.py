import json
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from agents.models import Agent
from agents.services import AgentService
from auth.utils import auth, get_user_org_info
from accounts.permissions import require_service_auth
from logger import Backend
from agents.types import PolicyContradiction
from agents.defaults import get_default_contradictions


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def update_policy(request):
    try:
        data = json.loads(request.body)
        agent_id = data.get('agent_id')
        org_id = data.get('org_id')
        system_prompt = data.get('system_prompt')
        contradictions = data.get('contradictions')
        system_prompt_config = data.get('system_prompt_config')

        Backend.info(f"Got data is: {data}")

        if not all([agent_id, system_prompt, org_id]):
            return JsonResponse({"error": "agent_id, system_prompt, and org_id are required"}, status=400)
        
        #validate contradictions
        if contradictions:
            try:
                contradictions = PolicyContradiction(**contradictions)
            except Exception as e:
                # Policy contradiction is not valid, so we need to return the default contradictions
                contradictions = get_default_contradictions()

        Backend.info(f"Updating policy for agent: {agent_id}")

        _ = AgentService.update_policy(
            agent_id,
            org_id,
            system_prompt,
            contradictions,
            system_prompt_config
        )

        Backend.info(f"Finished updating policy for agent: {agent_id}")
        return JsonResponse({"message": "Policy updated successfully"}, status=200)

    except Agent.DoesNotExist:
        error_msg = f"Agent with id {agent_id} not found in organization {org_id}"
        Backend.error(error_msg)
        return JsonResponse({"error": error_msg}, status=404)
    except Exception as e:
        error_msg = f"Error updating policy for agent {agent_id}: {str(e)}"
        Backend.error(error_msg)
        return JsonResponse({"error": error_msg}, status=500)


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def update_system_prompt_status(request):
    try:
        data = json.loads(request.body)
        agent_id = data.get('agent_id')
        org_id = data.get('org_id')
        status = data.get('status')

        if not all([agent_id, org_id, status]):
            return JsonResponse({"error": "agent_id, org_id, and status are required"}, status=400)

        AgentService.update_system_prompt_status(agent_id=agent_id, org_id=org_id, status=status)
        return JsonResponse({"message": "Status updated successfully"}, status=200)

    except Exception as e:
        Backend.error(f"Error in update_system_prompt_status: {str(e)}")
        return JsonResponse({"error": str(e)}, status=500) 


@api_view(["POST"])
@permission_classes([require_service_auth({'jobs'})])
def update_contradiction_status(request):
    try:
        data = json.loads(request.body)
        agent_id = data.get("agent_id")
        org_id = data.get("org_id")
        status = data.get("contradiction_status")
        contradictions = data.get("contradictions")

        if not all([agent_id, org_id, status]):
            return JsonResponse(
                {"error": "agent_id, org_id, and contradiction_status are required"},
                status=400,
            )

        AgentService.update_contradiction_status(
            agent_id=agent_id,
            org_id=org_id,
            status=status,
            contradictions=contradictions,
        )
        return JsonResponse(
            {"message": "Contradiction status updated successfully"}, status=200
        )

    except Exception as e:
        Backend.error(f"Error in update_contradiction_status: {str(e)}")
        return JsonResponse({"error": str(e)}, status=500)
