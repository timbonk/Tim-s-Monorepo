"""
API views for repository export/import functionality.

Provides endpoints for git sync jobs to export and import team configurations.
"""

import json
import traceback

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from accounts.permissions import require_service_auth
from agents.git_sync.platform_reader import get_team_export_data
from agents.git_sync.platform_writer import import_team_data
from logger import Backend


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def export_team_data(request):
    """
    Export team agent configurations as structured JSON data.

    Service-to-service endpoint (requires JOBS_API_TOKEN).
    Returns raw data that the jobs service converts to filesystem format.
    """
    try:
        try:
            body = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        team_id = body.get('team_id')

        if not team_id:
            return JsonResponse(
                {"error": "team_id is required"},
                status=400
            )

        # Collect export data (no filesystem operations)
        data = get_team_export_data(
            team_id=team_id,
        )

        return JsonResponse({
            "success": True,
            "data": data,
        })

    except Exception as e:
        Backend.error(
            f"Error exporting team data: {str(e)}\n"
            f"{traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Failed to export team: {str(e)}"},
            status=500
        )


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def import_team_data_view(request):
    """
    Import team agent configurations from structured JSON data.

    Service-to-service endpoint (requires JOBS_API_TOKEN).
    Receives JSON data from jobs service and creates/updates database records.

    Automatically triggers recomputation jobs for newly imported agents and shared policies.
    """
    try:
        try:
            body = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        team_id = body.get('team_id')
        org_id = body.get('org_id')
        import_data = body.get('import_data')

        if not team_id or not org_id:
            return JsonResponse(
                {"error": "team_id and org_id are required"},
                status=400
            )

        if not import_data:
            return JsonResponse(
                {"error": "import_data is required"},
                status=400
            )

        # Import data into database
        summary = import_team_data(
            import_data=import_data,
            org_id=org_id,
            team_id=team_id,
        )

        return JsonResponse({
            "success": True,
            "summary": summary,
        })

    except Exception as e:
        Backend.error(
            f"Error importing team data: {str(e)}\n"
            f"{traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Failed to import team: {str(e)}"},
            status=500
        )
