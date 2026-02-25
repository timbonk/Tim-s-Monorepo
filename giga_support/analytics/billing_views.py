"""Billing metrics API endpoints."""

import json
import traceback

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from accounts.permissions import HasValidTeamAccess
from auth.utils import auth, get_user_org_info
from logger import Backend
from services.billing_service import service as billing_service
from services.billing_service.types import BillingMetricsRequest


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_billing_metrics(request):
    """Get billing metrics for an organization and billing cycle."""
    try:
        user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        data = json.loads(request.body)
        try:
            request_model = BillingMetricsRequest(**data)
        except Exception as e:
            return JsonResponse({"error": f"Invalid request: {str(e)}"}, status=400)

        # Do not default to resolved_team here — omit team_id to get org-wide metrics
        team_id = request_model.team_id

        response = billing_service.get_billing_metrics(
            org_id=user_info["org_id"],
            billing_cycle=request_model.billing_cycle,
            team_id=team_id,
        )

        return JsonResponse(response.model_dump(), status=200)

    except Exception as e:
        Backend.error(f"Error computing billing metrics: {str(e)}, traceback: {traceback.format_exc()}", api="get_billing_metrics")
        return JsonResponse({"error": "An error occurred while computing billing metrics"}, status=500)
