from __future__ import annotations

"""Views dedicated to Insight runs.

These endpoints mirror the Resolution Rate Improvement run endpoints but operate
on the Insight models (Insight, InsightRun, InsightRunItem).
"""

import json
import traceback
from typing import Optional
from datetime import date

from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework import status
from django.shortcuts import get_object_or_404

from propelauth_py import _validate_api_key  # type: ignore

from .models import InsightRun, InsightRunItem, Insight
from .serializers import (
    CreateInsightRunSerializer,
    InsightRunSerializer,
    InsightSerializer,
    InsightListSerializer,
    CreateInsightSerializer,
    INSIGHT_LIST_MODEL_FIELDS,
)
from .types import InsightTimePeriod, InsightClusterConfig
from services.types import TicketMedium, TicketFilter
from services.tickets_service import tickets_service
from constants import DEFAULT_TIMEZONE
from accounts.permissions import require_service_auth
from accounts.models import OrgConfig
from analytics.views import get_user_org_info  # reuse helper
from auth.utils import auth
from accounts.permissions import HasValidTeamAccess
from logger import Backend
from analytics.constants import GIGAML_ORG_IDS
from analytics.llm.summarization import get_summarization_prompt
from analytics.llm.models import SummarizationPromptResponse
from analytics.services.insight_utils import update_insight_definition
from accounts.services import TeamService

# Local validation schema (mirrors fields required by jobs backend)
from pydantic import BaseModel, ValidationError, Field


# ---------------------------------------------------------------------------
# Validation schema for incoming Insight payloads going to jobs backend
# ---------------------------------------------------------------------------

class InsightPayload(BaseModel):
    """Subset of the Insight schema needed to queue a run."""

    id: str
    org_id: str
    name: str
    description: str | None = None
    ticket_medium: str
    sample_size: int = Field(gt=0)
    run_period: str  # daily | weekly | monthly
    ticket_filter_config: dict | None = None
    org_id_to_submit: str | None = None
    summarization_prompt: str
    is_amazon_connect: bool = False
    objective: str
    # Whether to run clustering (PCA / HDBSCAN). Optional – defaults handled downstream.
    cluster_config: InsightClusterConfig | None = None
    agent_template_id: str | None = None
    # Optional lookback override for manual runs (YYYY-MM-DD)
    start_date_override: date | None = None


@api_view(["POST"])
@permission_classes([require_service_auth({'jobs'})])
def submit_insight_run(request):
    """Persist a newly generated InsightRun with nested InsightRunItems.

    Expected JSON body matches CreateInsightRunSerializer schema.
    Only the jobs backend (or other internal callers) should use this endpoint.
    """

    try:
        data = json.loads(request.body)
        serializer = CreateInsightRunSerializer(data=data)
        if serializer.is_valid():
            run: InsightRun = serializer.save()
            return JsonResponse(InsightRunSerializer(run).data, status=status.HTTP_201_CREATED)
        else:
            Backend.error(f"Invalid data on submit_insight_run: {serializer.errors}")
            return JsonResponse({"error": "Invalid data", "details": serializer.errors}, status=400)
    except Exception as e:
        Backend.error(
            f"Error submitting insight run: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(e)}, status=500)


# ---------------------------------------------------------------------------
# Public endpoints for retrieving insight runs (org authenticated users)
# ---------------------------------------------------------------------------


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_insight_runs(request):
    """Return the ten most recent InsightRuns (within time range) plus tickets for a run item.

    Request body structure:
    {
        "filter": {
            "insight_id": "<uuid>",
            "run_id": "<run_id>",        # optional, if provided this run will be prioritized
            "item_id": "<run_item_id>",  # optional, default first item
            "time_period": "today",       # see InsightTimePeriod
            "timezone": "America/Los_Angeles"
        }
    }
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        data: dict = json.loads(request.body)
        filter_params = data.get("filter", {})

        insight_id: str | None = filter_params.get("insight_id")
        ticket_medium: str | None = filter_params.get("ticket_medium")

        org_id = user_info["org_id"]
        # Team scoping via DRF permission; default team if none provided
        resolved_team = getattr(request, 'resolved_team', None)

        # If neither insight_id nor ticket_medium provided, we'll default to all mediums
        # for the user's organisation.

        time_period = filter_params.get("time_period", InsightTimePeriod.TODAY)
        tz_str = filter_params.get("timezone", DEFAULT_TIMEZONE)
        run_id: str = filter_params.get("run_id", "")
        item_id: str = filter_params.get("item_id", "")

        # ------------------------------------------------------------------
        # Build base queryset scoped to the user's organisation and timeframe
        # ------------------------------------------------------------------
        runs_qs = (
            InsightRun.objects.select_related("insight")
            .filter(
                insight__org_id=org_id,
            )
        )

        # Prefetch nested items to avoid N+1 when serializing runs
        runs_qs = runs_qs.prefetch_related("items")

        if resolved_team:
            runs_qs = runs_qs.filter(insight__team_id=str(resolved_team.id))

        # Optionally narrow by specific insight or ticket_medium
        if insight_id:
            runs_qs = runs_qs.filter(insight_id=insight_id)
        if ticket_medium:
            runs_qs = runs_qs.filter(insight__ticket_medium=ticket_medium)

        # Order by newest first and cap to 10
        runs = list(runs_qs.order_by("-created_at")[:10])

        if not runs:
            return JsonResponse(
                {
                    "runs": [],
                    "tickets": [],
                    "pagination": {
                        "total": 0,
                        "total_unfiltered": 0,
                        "page": 1,
                        "items_per_page": 10,
                        "total_pages": 0,
                        "has_next": False,
                        "has_previous": False,
                    },
                }
            )

        # If run_id is provided, find that specific run and prioritize it
        target_run = None
        if run_id:
            # Find the specified run in our results
            for run in runs:
                if run.id == run_id:
                    target_run = run
                    break
            
            # If the specified run is not in our recent 10, fetch it separately
            if not target_run:
                try:
                    target_run = InsightRun.objects.select_related('insight').prefetch_related('items').get(
                        id=run_id,
                        insight_id=insight_id
                    )
                    if target_run:
                        # Add it to the beginning of our runs list
                        runs = [target_run] + list(runs)[:9]  # Keep total at 10
                except InsightRun.DoesNotExist:
                    return JsonResponse({"error": f"Run {run_id} not found"}, status=404)

        # Ensure org security: the insight's org must match user org
        # Check the first run's org (all runs should have the same insight)
        first_run = runs[0]
        if first_run.insight.org_id != org_id:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        # Serialize all runs
        runs_data = [InsightRunSerializer(run).data for run in runs]

        # Prepare tickets (if any) - using the target run if specified, otherwise first run
        tickets = []
        pagination = {
            "total": 0,
            "total_unfiltered": 0,
            "page": 1,
            "items_per_page": 10,
            "total_pages": 0,
            "has_next": False,
            "has_previous": False,
        }

        # Use target_run if specified, otherwise use first_run
        run_for_tickets = target_run if target_run else first_run

        if run_for_tickets.items.exists():
            try:
                item: InsightRunItem = (
                    run_for_tickets.items.get(id=item_id) if item_id else run_for_tickets.items.first()
                )
                if item and item.ticket_ids:
                    ticket_medium = run_for_tickets.insight.ticket_medium

                    filter_obj = TicketFilter(
                        conversation_ids=item.ticket_ids,
                        ticket_medium=ticket_medium,
                        page=1,
                        items_per_page=10,
                    )

                    if ticket_medium == TicketMedium.CHAT:
                        tickets_response = tickets_service.get_chat_tickets(
                            org_id=run_for_tickets.insight.org_id, filter_params=filter_obj
                        )
                    elif ticket_medium == TicketMedium.VOICE:
                        tickets_response = tickets_service.get_voice_tickets(
                            org_id=run_for_tickets.insight.org_id, filter_params=filter_obj
                        )
                    elif ticket_medium == TicketMedium.EMAIL:
                        tickets_response = tickets_service.get_email_tickets(
                            org_id=run_for_tickets.insight.org_id, filter_params=filter_obj
                        )
                    else:
                        tickets_response = None

                    if tickets_response:
                        tickets = [t.model_dump(mode="json") for t in tickets_response.tickets]
                        pagination = tickets_response.pagination.model_dump()
            except InsightRunItem.DoesNotExist:
                return JsonResponse({"error": "Run item not found"}, status=404)

        return JsonResponse(
            {"runs": runs_data, "tickets": tickets, "pagination": pagination},
            status=200,
        )

    except Exception as e:
        Backend.error(f"Error fetching insight runs: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_insight_run(request, run_id: str):
    """Retrieve a specific InsightRun by ID (if it belongs to user's org)."""

    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        run = InsightRun.objects.select_related("insight").get(id=run_id)
        if run.insight.org_id != user_info["org_id"]:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        serializer = InsightRunSerializer(run)
        return JsonResponse(serializer.data, status=200)
    except InsightRun.DoesNotExist:
        return JsonResponse({"error": f"Insight run {run_id} not found"}, status=404)
    except Exception as e:
        Backend.error(f"Error getting insight run: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


# ---------------------------------------------------------------------------
# Internal (jobs) endpoint
# ---------------------------------------------------------------------------


@api_view(["POST"])
@permission_classes([require_service_auth({'jobs'})])
def list_org_insights_internal(request):
    """Return active insights for specified org (internal jobs caller)."""

    try:
        body = json.loads(request.body)
        org_id = body.get("org_id")
        if not org_id:
            return JsonResponse({"error": "org_id is required"}, status=400)

        insights_qs = Insight.objects.filter(org_id=org_id, is_active=True).only(*INSIGHT_LIST_MODEL_FIELDS)
        
        # Batch fetch OrgConfig to avoid N+1 queries on is_amazon_connect property
        org_configs = {oc.org_id: oc for oc in OrgConfig.objects.filter(org_id=org_id)}
        
        data = InsightListSerializer(insights_qs, many=True, context={'org_configs': org_configs}).data
        return JsonResponse({"insights": data}, status=200)
    except Exception as exc:  # pylint: disable=broad-except
        Backend.error(
            f"Error listing insights for org: {exc}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(exc)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_org_insights(request):
    """Return active insights for the authenticated user's org."""

    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        org_id = user_info["org_id"]

        # --------------------------------------------------------------
        # Optional filtering by ticket medium
        # --------------------------------------------------------------
        try:
            body = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Body must be valid JSON"}, status=400)

        ticket_medium: str | None = body.get("ticket_medium")
        # Use resolved team from DRF permission (falls back to default team if none provided)
        resolved_team = getattr(request, 'resolved_team', None)

        insights_qs = Insight.objects.filter(org_id=org_id, is_active=True)
        if resolved_team:
            insights_qs = insights_qs.filter(team_id=str(resolved_team.id))

        # Validate ticket_medium before applying the filter to avoid silent failures
        if ticket_medium:
            try:
                # Convert to enum to ensure validity – this will raise ValueError if invalid
                valid_medium = TicketMedium(ticket_medium)
            except ValueError:
                Backend.warning(
                    f"Invalid ticket_medium provided: {ticket_medium}",
                    api="list_org_insights",
                )
                return JsonResponse({"error": "Invalid ticket_medium"}, status=400)

            # Apply the validated filter
            insights_qs = insights_qs.filter(ticket_medium=valid_medium.value)

        insights_qs = insights_qs.only(*INSIGHT_LIST_MODEL_FIELDS)
        
        # Batch fetch OrgConfig to avoid N+1 queries on is_amazon_connect property
        org_configs = {oc.org_id: oc for oc in OrgConfig.objects.filter(org_id=org_id)}
        
        data = InsightListSerializer(insights_qs, many=True, context={'org_configs': org_configs}).data

        return JsonResponse({"insights": data}, status=200)

    except Exception as exc:  # pylint: disable=broad-except
        Backend.error(
            f"Error listing insights for org: {exc}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(exc)}, status=500)


# ---------------------------------------------------------------------------
# Queue an Insight run (front-end ‑> giga_support ‑> jobs)
# ---------------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def create_insight_run(request):
    """Queue a new InsightRun via the jobs service.

    Request body must be the exact JSON payload expected by the jobs backend
    (`insights.run_insight` – basically the serialized `Insight` model with an
    optional `org_id_to_submit`).
    """

    try:
        user_info = get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        user_org_id = user_info["org_id"]

        try:
            body_dict_raw = json.loads(request.body or "{}")
        except Exception:
            return JsonResponse({"error": "Body must be valid JSON"}, status=400)

        # Insight run payload should not include team fields; FE won't send them

        # Validate against the canonical Insight schema used by jobs backend
        try:
            validated_insight = InsightPayload.model_validate(body_dict_raw)
        except ValidationError as ve:
            return JsonResponse({"error": "Invalid insight payload", "details": ve.errors()}, status=400)

        body_dict = validated_insight.model_dump(mode="json")
        # Jobs payload remains unchanged

        try:
            org_conf = OrgConfig.objects.filter(org_id=body_dict["org_id"]).first()
            body_dict["is_amazon_connect"] = getattr(org_conf, "is_amazon_connect", False) if org_conf else False
        except Exception:  # noqa: E722  # pylint: disable=broad-except
            body_dict["is_amazon_connect"] = False

        # Ensure consistency by populating org_id_to_submit for downstream logic
        body_dict["org_id_to_submit"] = user_org_id

        if user_org_id not in GIGAML_ORG_IDS and body_dict["org_id"] != user_org_id:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        from clients.jobs import jobs_client  # local import

        try:
            job_response = jobs_client.create_insight_run(body_dict)
            return JsonResponse(job_response, status=200)

        except Exception as exc:
            return JsonResponse(
                {"error": "Failed to queue insight run", "details": str(exc)},
                status=500,
            )

    except Exception as exc:  # pylint: disable=broad-except
        Backend.error(
            f"Error creating insight run: {exc}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(exc)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_insight(request):
    """Create a new Insight definition for the authenticated user's organisation.

    Request body must include the fields defined in CreateInsightSerializer. Users from
    GigaML organisations (see GIGAML_ORG_IDS) may create Insights for other orgs by
    specifying a different `org_id` in the payload.
    """

    try:
        # Resolve user/org info from auth
        user_info = get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        user_org_id = user_info["org_id"]

        # Parse JSON body
        try:
            body_dict: dict = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Body must be valid JSON"}, status=400)

        # --------------------------------------------------------------
        # Handle analyst objective ("what_does_user_want_to_know")
        # --------------------------------------------------------------
        # When clustering is disabled, we skip asking the user for their
        # objective entirely and persist an empty string instead.
        # This avoids an unnecessary UI step while keeping the field
        # consistent in the DB.

        cluster_cfg: dict = body_dict.get("cluster_config", {}) or {}
        clustering_enabled: bool = cluster_cfg.get("enabled", True)

        what_does_user_want_to_know: Optional[str] = body_dict.pop(
            "what_does_user_want_to_know", None
        )

        if clustering_enabled:
            # Clustering enabled – objective is mandatory
            if not what_does_user_want_to_know:
                return JsonResponse(
                    {
                        "error": "'what_does_user_want_to_know' is a required field when clustering is enabled",
                        "details": {"what_does_user_want_to_know": ["This field is required."]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            body_dict["objective"] = what_does_user_want_to_know
        else:
            # Clustering disabled – silently set empty objective
            body_dict["objective"] = ""

        # Remove team_id from body before serializer validation; team is resolved server-side via permission
        client_team_id: str | None = body_dict.pop("team_id", None)

        serializer = CreateInsightSerializer(data=body_dict)
        if not serializer.is_valid():
            return JsonResponse(
                {"error": "Invalid data", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        insight_org_id: str = serializer.validated_data.get("org_id")

        # Security check – user must only create insights for their own organisation
        if insight_org_id != user_org_id:
            return JsonResponse({"error": "Unauthorized"}, status=401)

        # --------------------------------------------------------------
        # Generate summarisation prompt (only needed when clustering on)
        # --------------------------------------------------------------
        if clustering_enabled:
            summarization_prompt: SummarizationPromptResponse = get_summarization_prompt(
                what_does_user_want_to_know or "",
                ticket_filter_config=body_dict.get("ticket_filter_config"),
            )

            if summarization_prompt.extra_clarification_needed:
                # Ask the user to clarify their question before creating the insight
                return JsonResponse({
                    "extra_clarification_needed": True,
                    "question_to_ask_user": summarization_prompt.question_to_ask_user,
                }, status=status.HTTP_200_OK)

            summary_prompt_to_save = summarization_prompt.summary_prompt
        else:
            # Clustering disabled – use a generic summary prompt (not used downstream)
            summary_prompt_to_save = (
                "Provide a concise 2-3 sentence summary describing the key points of the "
                "conversation. Focus on the customer's issue and the final outcome."
            )

        # Resolve team from DRF permission and attach to new Insight
        resolved_team = getattr(request, 'resolved_team', None)

        # Save the Insight instance with team scoping
        insight = serializer.save(
            summarization_prompt=summary_prompt_to_save,
            objective=body_dict["objective"],
            team=resolved_team,
        )

        return JsonResponse(InsightSerializer(insight).data, status=status.HTTP_201_CREATED)

    except Exception as exc:
        Backend.error(
            f"Error creating insight: {exc}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(exc)}, status=500)


# ---------------------------------------------------------------------------
# Update an existing Insight (front-end ‑> giga_support)
# ---------------------------------------------------------------------------


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
# pylint: disable=too-many-branches,too-many-return-statements
# The logic mirrors create_insight but operates on an existing instance.
def update_insight(request, insight_id: str):
    """Update an existing Insight definition for the authenticated user's organisation.

    This uses POST (instead of PATCH/PUT) to conform to existing API conventions.

    The request body may include any subset of Insight fields (partial update).
    """

    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if "error" in user_info:
            return JsonResponse({"error": user_info["error"]}, status=404)

        user_org_id: str = user_info["org_id"]

        # Ensure the insight exists, belongs to the user's org, and is in the resolved team
        resolved_team = getattr(request, 'resolved_team', None)
        filters = {
            'id': insight_id,
            'org_id': user_org_id,
        }
        if resolved_team:
            filters['team_id'] = str(resolved_team.id)
        insight: Insight = get_object_or_404(Insight, **filters)

        # DRF parses JSON automatically; request.data is already a dict
        body_dict: dict = request.data  # type: ignore[arg-type]

        if not body_dict:
            return JsonResponse({"error": "No update fields provided"}, status=400)

        updated_insight, error_response = update_insight_definition(
            insight=insight,
            body_dict=body_dict,
        )

        if error_response is not None:
            return error_response

        assert updated_insight is not None
        return JsonResponse(InsightSerializer(updated_insight).data, status=200)

    except Exception as exc:  # pylint: disable=broad-except
        Backend.error(
            f"Error updating insight: {exc}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(exc)}, status=500) 
