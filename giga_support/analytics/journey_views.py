import json
import traceback
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from services.types import TicketFilter
from analytics.views import get_user_org_info
from auth.utils import auth
from logger import Backend
from clients.elastic import elastic_client
from analytics.services.journey_service import journey_service


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def get_journey(request):
    """Return journey chart data (node chart) with associated ticket IDs.

    Request body:
    {
        "filter": {
            "ticket_medium": "voice",  # voice, chat, email
            "time_range": {
                "start_time": 1234567890000,
                "end_time": 1234567890000,
                "timezone": "America/Los_Angeles"
            },
            "ticket_types": ["support", "sales"],
            "intents": ["billing", "technical"],
            "tags": ["urgent", "bug"],
            "resolution_statuses": ["resolved", "transferred"],
            "agent_ids": ["agent1", "agent2"],
            "status": ["live", "resolved"],  # or "statuses": ["live", "resolved"]
            "duration_range": {
                "min": 0,
                "max": 300
            },
            "keywords": ["search term", "another term"],  # Search keywords
            "page": 1,
            "items_per_page": 10
        },
        "journey_steps": [
            "intent",
            "sub_intents",  # Array of sub-intents, each string becomes a separate step
            "tag",
            "resolution_status"
        ]
    }
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        data: dict = json.loads(request.body)
        filter_data = data.get("filter", {})
        journey_steps = data.get("journey_steps", ["intent", "tag", "resolution_status"])

        # Convert statuses to status if provided (for compatibility)
        if "statuses" in filter_data and "status" not in filter_data:
            filter_data["status"] = filter_data.pop("statuses")

        # Create TicketFilter object from the filter data
        try:
            filter_params = TicketFilter(**filter_data)
        except Exception as e:
            Backend.error(f"Error creating TicketFilter: {str(e)}")
            return JsonResponse({"error": f"Invalid filter parameters: {str(e)}"}, status=400)

        # Get the appropriate index for the ticket medium
        org_id = user_info["org_id"]
        # org_id = "da5f987a-59ad-42b6-95bd-483c80256ff4"
        index = elastic_client.get_read_index_by_ticket_medium(org_id, filter_params.ticket_medium)
        
        # Process node chart using the journey service
        node_chart_response = journey_service.process_dynamic_node_chart(
            org_id=org_id,
            filter_params=filter_params,
            index=index,
            journey_steps=journey_steps
        )
        
        if not node_chart_response:
            return JsonResponse({
                "chart_data": None,
                "ticket_ids": [],
                "pagination": {
                    "total": 0,
                    "page": filter_params.page,
                    "items_per_page": filter_params.items_per_page,
                    "total_pages": 0,
                    "has_next": False,
                    "has_previous": False,
                }
            }, status=200)

        # Extract ticket IDs from the node chart data
        ticket_ids = journey_service.extract_ticket_ids_from_node_chart(node_chart_response, org_id, filter_params, index, journey_steps)

        return JsonResponse({
            "chart_data": node_chart_response,
            "ticket_ids": ticket_ids["ticket_ids"],
            "pagination": ticket_ids["pagination"]
        }, status=200)

    except Exception as e:
        Backend.error(f"Error fetching journey chart: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500) 