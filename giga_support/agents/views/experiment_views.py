import traceback
import json
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from auth.utils import auth, get_user_org_info
from logger import Backend
from agents.experiment_service import ExperimentService


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_experiments(request):
    try:
        data = json.loads(request.body)
        agent_template_id = data.get('agent_template_id')

        if not agent_template_id:
            Backend.error(f"Error agent_template_id is required")
            return JsonResponse({"error": "agent_template_id is required"}, status=400)

        user_info = get_user_org_info(request.propelauth_user)
        if not user_info:
            Backend.error(f"Error user not found")
            return JsonResponse({"error": "User not found"}, status=401)

        experiments = ExperimentService.get_experiments(
            org_id=user_info['org_id'],
            agent_template_id=agent_template_id,
        )
        return JsonResponse(experiments, safe=False, status=200)

    except json.JSONDecodeError:
        Backend.error(f"Error getting experiments, agent_template_id: {agent_template_id}, invalid JSON")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error getting experiments, agent_template_id: {agent_template_id}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_or_update_experiment(request):
    try:
        data = json.loads(request.body)
        experiment_id = data.get('id')
        agent_template_id = data.get('agent_template_id')
        name = data.get('name')
        status = data.get('status')
        control_agent = data.get('control_agent')
        description = data.get('description')
        variants = data.get('variants', [])
        full_name = data.get('full_name')

        if not all([agent_template_id, name, control_agent, status]):
            Backend.error(f"Error agent_template_id, name, status, and control_agent are required")
            return JsonResponse({"error": "agent_template_id, name, and control_agent are required"}, status=400)

        user_info = get_user_org_info(request.propelauth_user)
        if not user_info:
            Backend.error(f"Error user not found")
            return JsonResponse({"error": "User not found"}, status=401)
        
        if not user_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return JsonResponse({"error": "Invalid"}, status=400)

        experiment = ExperimentService.create_or_update_experiment(
            org_id=user_info['org_id'],
            user_id=user_info['user_id'],
            agent_template_id=agent_template_id,
            name=name,
            full_name=full_name,
            status=status,
            control_agent=control_agent,
            description=description,
            variants=variants,
            experiment_id=experiment_id       
        )
        return JsonResponse(experiment, status=200)

    except json.JSONDecodeError:
        Backend.error(f"Error creating or updating experiment, agent_template_id: {agent_template_id}, invalid JSON")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error creating or updating experiment, agent_template_id: {agent_template_id}, {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def delete_experiment(request):
    try:
        data = json.loads(request.body)
        experiment_id = data.get('experiment_id')

        if not experiment_id:
            Backend.error(f"Error experiment id is required")
            return JsonResponse({"error": "experiment_id is required"}, status=400)

        user_info = get_user_org_info(request.propelauth_user)
        if not user_info:
            Backend.error(f"Error user not found")
            return JsonResponse({"error": "User not found"}, status=401)
        
        if not user_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return JsonResponse({"error": "Invalid"}, status=400)

        ExperimentService.delete_experiment(
            org_id=user_info['org_id'],
            experiment_id=experiment_id
        )
        return JsonResponse({"message": "Experiment deleted successfully"}, status=200)

    except json.JSONDecodeError:
        Backend.error(f"Error deleting experiment, experiment_id: {experiment_id}, invalid JSON")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error deleting experiment, experiment_id: {experiment_id}, {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)