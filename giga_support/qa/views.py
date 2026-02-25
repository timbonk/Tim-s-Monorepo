from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from auth.utils import auth, get_user_org_info, get_org_users
from agents.models import AgentTemplate, Agent
from accounts.team_access import resolve_and_enforce_team
from accounts.permissions import HasValidTeamAccess
from .models import QATicket
from .serializers import QAAttributesSerializer, QATicketSerializer, QAUpdateSerializer, QACreateSerializer
from .types import QAPriority, QAStatus, AutoAssignQATicketsRequest
from qa.services.qa_dashboard_service import create_qa_dashboard_view
import traceback
import json
from logger import Backend
import uuid
from constants import QA_TICKET_ID_PREFIX
from django.core.paginator import Paginator
from django.db.models import Q
from services.tickets_service import TicketsService
from services.types import TicketMedium, TicketFilter, TimeRange, DurationRange, THREE_MONTHS_IN_MS, get_current_timestamp_ms
from django.utils import timezone
from datetime import datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo
from analytics.constants import GIGAML_ORG_IDS
from clients.elastic import ElasticClient

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_all QA tickets: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    try:
        # Initialize tickets service
        tickets_service = TicketsService()

        # Get parameters from request body
        data = json.loads(request.body) if request.body else {}

        # Get resolved team from permission class
        resolved_team = getattr(request, 'resolved_team', None)

        page = max(1, int(data.get('page', 1)))
        items_per_page = min(100, max(1, int(data.get('items_per_page', 20))))
        agent_template_id = data.get('agent_template_id')
        ticket_medium = data.get('ticket_medium')
        reviewer_id = data.get('reviewer_id')
        priority = data.get('priority')
        status_filter = data.get('status')
        is_giga_only = data.get('is_giga_only')
        sort_by = data.get('sort_by', 'created_at')
        sort_order = data.get('sort_order', 'desc')
        keyword = data.get('keyword')  # New keyword parameter for ticket_id
        time_range = data.get('time_range')  # Time range filter

        # Validate sort_by field
        allowed_sort_fields = ['created_at', 'priority', 'status', 'reviewer_name']
        if sort_by not in allowed_sort_fields:
            sort_by = 'created_at'

        # Build query
        query = Q(org_id=org_id)

        # Apply team scoping to agent filters
        if resolved_team:
            # Get all agent_template_ids for this team
            team_agent_template_ids = list(
                AgentTemplate.objects.filter(
                    org_id=org_id,
                    team_id=resolved_team.id
                ).values_list('id', flat=True)
            )

            # If user also filtered by agent_template_id, intersect with team's agents
            if agent_template_id:
                if agent_template_id not in team_agent_template_ids:
                    # Requested agent doesn't belong to this team - return empty result
                    return Response({
                        'qa_tickets': [],
                        'pagination': {
                            'total': 0,
                            'page': page,
                            'items_per_page': items_per_page,
                            'total_pages': 0,
                            'has_next': False,
                            'has_previous': False
                        }
                    }, status=200)
                else:
                    query &= Q(agent_template_id=agent_template_id)
            else:
                # Filter to only team's agents
                query &= Q(agent_template_id__in=team_agent_template_ids)
        elif agent_template_id:
            # No team scoping, just agent filter
            query &= Q(agent_template_id=agent_template_id)
        if ticket_medium:
            query &= Q(ticket_medium=ticket_medium)
        if reviewer_id:
            query &= Q(reviewer_id=reviewer_id)
        if priority:
            query &= Q(priority=priority)
        if status_filter:
            query &= Q(status=status_filter)
        if is_giga_only is not None:
            query &= Q(is_giga_only=is_giga_only)
        
        # Security check: Only users who are members of GigaML orgs can access is_giga_only=True tickets
        user_orgs = request.propelauth_user.get_orgs()
        user_gigaml_orgs = [org.org_id for org in user_orgs if org.org_id in GIGAML_ORG_IDS]
        if not user_gigaml_orgs:
            # Users not in any GigaML org cannot see is_giga_only=True tickets
            query &= Q(is_giga_only=False)
        
        if keyword:
            query &= Q(ticket_id__icontains=keyword)  # Case-insensitive keyword on ticket_id

        # Time range filtering
        if time_range:
            start_time = time_range.get('start_time')
            end_time = time_range.get('end_time')
            if start_time:
                # Convert epoch milliseconds to timezone-aware datetime
                start_dt = datetime.fromtimestamp(start_time / 1000, tz=dt_timezone.utc)
                query &= Q(created_at__gte=start_dt)
            if end_time:
                # Convert epoch milliseconds to timezone-aware datetime
                end_dt = datetime.fromtimestamp(end_time / 1000, tz=dt_timezone.utc)
                query &= Q(created_at__lte=end_dt)

        # Apply sorting
        if sort_order.lower() == 'desc':
            sort_by = f'-{sort_by}'
        
        # Get QA tickets
        qa_tickets = QATicket.objects.filter(query).order_by(sort_by)
        
        # Paginate
        paginator = Paginator(qa_tickets, items_per_page)
        page_obj = paginator.get_page(page)
        
        # Get associated ticket data from Elasticsearch in batches by medium
        qa_tickets_with_data = []

        # --------------------------------------------------------------
        # 1. Collect ticket IDs for each medium on the current page
        # --------------------------------------------------------------
        voice_ids: list[str] = []
        chat_ids: list[str] = []
        email_ids: list[str] = []
        for qa_ticket in page_obj:
            if qa_ticket.ticket_medium == TicketMedium.VOICE.value:
                voice_ids.append(qa_ticket.ticket_id)
            elif qa_ticket.ticket_medium == TicketMedium.CHAT.value:
                chat_ids.append(qa_ticket.ticket_id)
            elif qa_ticket.ticket_medium == TicketMedium.EMAIL.value:
                email_ids.append(qa_ticket.ticket_id)

        # --------------------------------------------------------------
        # 2. Fetch tickets in at most three Elasticsearch calls
        # --------------------------------------------------------------
        tickets_by_id: dict[str, dict] = {}
        try:
            if voice_ids:
                vf = TicketFilter(
                    ticket_medium=TicketMedium.VOICE,
                    conversation_ids=voice_ids,
                    items_per_page=len(voice_ids),
                )
                voice_resp = tickets_service.get_voice_tickets(org_id, vf).tickets
                tickets_by_id.update({t.call_id: t.model_dump() for t in voice_resp})

            if chat_ids:
                cf = TicketFilter(
                    ticket_medium=TicketMedium.CHAT,
                    conversation_ids=chat_ids,
                    items_per_page=len(chat_ids),
                )
                chat_resp = tickets_service.get_chat_tickets(org_id, cf).tickets
                tickets_by_id.update({t.conversation_id: t.model_dump() for t in chat_resp})

            if email_ids:
                ef = TicketFilter(
                    ticket_medium=TicketMedium.EMAIL,
                    conversation_ids=email_ids,
                    items_per_page=len(email_ids),
                )
                email_resp = tickets_service.get_email_tickets(org_id, ef).tickets
                tickets_by_id.update({t.conversation_id: t.model_dump() for t in email_resp})
        except Exception as e:
            Backend.error(f"Batch fetch of ticket data failed: {str(e)}",)

        # --------------------------------------------------------------
        # 3. Combine QA metadata with fetched ticket data
        # --------------------------------------------------------------
        for qa_ticket in page_obj:
            ticket_data = tickets_by_id.get(qa_ticket.ticket_id)
            qa_tickets_with_data.append({
                'id': qa_ticket.id,
                'agent_template_id': qa_ticket.agent_template_id,
                'agent_id': qa_ticket.agent_id,
                'ticket_id': qa_ticket.ticket_id,
                'ticket_medium': qa_ticket.ticket_medium,
                'org_id': qa_ticket.org_id,
                'flagged_by_id': qa_ticket.flagged_by_id,
                'reviewer_id': qa_ticket.reviewer_id,
                'reviewer_name': qa_ticket.reviewer_name,
                'assigned_at': qa_ticket.assigned_at,
                'created_at': qa_ticket.created_at,
                'updated_at': qa_ticket.updated_at,
                'call_notes': qa_ticket.call_notes,
                'priority': qa_ticket.priority,
                'status': qa_ticket.status,
                'review_comments': qa_ticket.review_comments,
                'ticket_data': ticket_data
            })
        
        # Create pagination info
        pagination_info = {
            'total': paginator.count,
            'page': page,
            'items_per_page': items_per_page,
            'total_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous()
        }
        
        response_data = {
            'qa_tickets': qa_tickets_with_data,
            'pagination': pagination_info
        }
        
        return Response(response_data, status=200)
        
    except Exception as e:
        Backend.error(f"Error getting QA tickets: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_attributes(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_attributes: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)
    org_id = user_org_info['org_id']
    try:
        data = json.loads(request.body) if request.body else {}

        # Get resolved team from permission class
        resolved_team = getattr(request, 'resolved_team', None)

        ticket_medium = data.get('ticket_medium')
        # Get all users in the org using the new utility function
        reviewers = get_org_users(org_id)

        # Get agents - filtered by team if applicable
        agents = []
        filtered_agents = AgentTemplate.objects.filter(org_id=org_id)

        # Filter agents by team
        if resolved_team:
            filtered_agents = filtered_agents.filter(team_id=resolved_team.id)

        for template in filtered_agents:
            agents.append({
                "agent_template_id": template.id,
                "agent_name": template.name
            })
        
        # Get all statuses and priorities
        statuses = [choice.value for choice in QAStatus]
        priorities = [choice.value for choice in QAPriority]
        
        attributes = {
            'reviewers': reviewers,
            'agents': agents,
            'statuses': statuses,
            'priorities': priorities
        }
        
        # If ticket_medium is provided, add it to the response
        if ticket_medium:
            attributes['ticket_medium'] = ticket_medium
        
        serializer = QAAttributesSerializer(data=attributes)
        if serializer.is_valid():
            return Response(serializer.data, status=200)
        else:
            return Response({"error": serializer.errors}, status=400)
            
    except Exception as e:
        Backend.error(f"Error getting QA attributes: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in create QA ticket: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        if not user_org_info.get('is_write_access', False):
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)
        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']
        # Validate create data using serializer
        data = json.loads(request.body)
        create_serializer = QACreateSerializer(data=data)
        if not create_serializer.is_valid():
            return Response({"error": create_serializer.errors}, status=400)
        
        validated_data = create_serializer.validated_data
        agent_id = validated_data['agent_id']
        ticket_id = validated_data['ticket_id']
        ticket_medium = validated_data['ticket_medium']
        reviewer_id = validated_data.get('reviewer_id')
        reviewer_name = validated_data.get('reviewer_name')
        call_notes = validated_data.get('call_notes', '')
        priority = validated_data.get('priority', QAPriority.PENDING.value)
        status = validated_data.get('status', QAStatus.BACKLOG.value)
        review_comments = validated_data.get('review_comments', '')
        is_giga_only = validated_data.get('is_giga_only', False)
        
        # Get agent_template_id from agent_id
        try:
            agent = Agent.objects.select_related('agent_template').get(
                id=agent_id,
                agent_template__org_id=org_id
            )
            agent_template_id = agent.agent_template.id
        except Agent.DoesNotExist:
            return Response({"error": "Agent not found or does not belong to this organization"}, status=404)
        
        # Validate ticket medium
        if ticket_medium not in TicketMedium:
            return Response({"error": "Invalid ticket_medium"}, status=400)
        
        # Check if QA ticket already exists for this ticket
        existing_qa = QATicket.objects.filter(
            org_id=org_id,
            ticket_id=ticket_id,
            ticket_medium=ticket_medium
        ).first()
        
        if existing_qa:
            return Response({"error": "QA ticket already exists for this ticket"}, status=400)
        
        # Create QA ticket with flagged_by_id set to current user
        qa_ticket = QATicket.objects.create(
            id=f"{QA_TICKET_ID_PREFIX}{uuid.uuid4()}",
            agent_template_id=agent_template_id,
            agent_id=agent_id,
            ticket_id=ticket_id,
            ticket_medium=ticket_medium,
            org_id=org_id,
            flagged_by_id=user_id,  # Set to current user creating the manual QA
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            call_notes=call_notes,
            priority=priority,
            status=status,
            review_comments=review_comments,
            is_giga_only=is_giga_only,
            created_at=timezone.now()
        )
        
        serializer = QATicketSerializer(qa_ticket)
        Backend.info(f"Successfully created QA ticket with id: {qa_ticket.id}")
        return Response(serializer.data, status=201)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error creating QA ticket: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def update(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in update QA ticket: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        
        if not user_org_info.get('is_write_access', False):
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)
        
        org_id = user_org_info['org_id']
        
        data = json.loads(request.body)
        qa_ticket_id = data.get('id')
        
        if not qa_ticket_id:
            return Response({"error": "id is required"}, status=400)
        
        try:
            qa_ticket = QATicket.objects.get(id=qa_ticket_id, org_id=org_id)
        except QATicket.DoesNotExist:
            return Response({"error": "QA ticket not found"}, status=404)
        
        # Validate update data using serializer
        update_serializer = QAUpdateSerializer(data=data, partial=True)
        if not update_serializer.is_valid():
            return Response({"error": update_serializer.errors}, status=400)
        
        # Update fields with validated data
        validated_data = update_serializer.validated_data
        for field, value in validated_data.items():
            setattr(qa_ticket, field, value)
        
        qa_ticket.save()
        
        serializer = QATicketSerializer(qa_ticket)
        Backend.info(f"Successfully updated QA ticket with id: {qa_ticket_id}")
        return Response(serializer.data, status=200)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error updating QA ticket: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def delete(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in delete QA ticket: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        
        # Only non-members (users with write access) can delete QA tickets
        if not user_org_info.get('is_write_access', False):
            Backend.error(f"Invalid role - only non-members can delete QA tickets")
            return Response({"error": "Only non-members can delete QA tickets"}, status=403)
        
        org_id = user_org_info['org_id']
        
        data = json.loads(request.body)
        qa_ticket_id = data.get('id')
        
        if not qa_ticket_id:
            return Response({"error": "id is required"}, status=400)
        
        try:
            qa_ticket = QATicket.objects.get(id=qa_ticket_id, org_id=org_id)
        except QATicket.DoesNotExist:
            return Response({"error": "QA ticket not found"}, status=404)
        
        qa_ticket.delete()
        
        Backend.info(f"Successfully deleted QA ticket with id: {qa_ticket_id}")
        return Response({"message": "QA ticket deleted successfully"}, status=200)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error deleting QA ticket: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def auto_assign(request):
    """Automatically create and assign QA tickets in bulk.

    Incoming payload must conform to ``AutoAssignQATicketsRequest``.
    Tickets are pulled from Elasticsearch via ``TicketsService`` and evenly
    distributed across the supplied reviewers. Already-QA-ed tickets are skipped.
    """

    try:
        # ------------------------------------------------------------------
        # 1. Auth & validation
        # ------------------------------------------------------------------
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in auto_assign QA ticket: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        org_id = user_org_info['org_id']
        requesting_user_id = user_org_info['user_id']

        data = json.loads(request.body or "{}")

        try:
            qa_req = AutoAssignQATicketsRequest.model_validate(data)
        except Exception as e:
            return Response({"error": f"Invalid payload: {str(e)}"}, status=400)

        # ------------------------------------------------------------------
        # 2. Build filter for tickets
        # ------------------------------------------------------------------
        ticket_medium_raw = qa_req.ticket_medium or TicketMedium.VOICE
        ticket_medium: TicketMedium = (
            TicketMedium(ticket_medium_raw) if isinstance(ticket_medium_raw, str) else ticket_medium_raw
        )

        tz_str = qa_req.timezone or "UTC"
        try:
            tzinfo = ZoneInfo(tz_str)
        except Exception:
            return Response({"error": f"Invalid timezone '{tz_str}'"}, status=400)

        def _date_to_epoch_ms(d):
            # Interpret the date at midnight in the specified timezone
            return int(datetime(d.year, d.month, d.day, tzinfo=tzinfo).timestamp() * 1000)

        start_time_ms = _date_to_epoch_ms(qa_req.from_date)
        end_time_ms = _date_to_epoch_ms(qa_req.to_date + timedelta(days=1))

        Backend.info(f"start_time_ms: {start_time_ms}, end_time_ms: {end_time_ms}, items_per_page: {max(qa_req.num_tickets * 5, 200)}")

        ticket_filter = TicketFilter(
            ticket_medium=ticket_medium,
            time_range=TimeRange(
                start_time=start_time_ms,
                end_time=end_time_ms,
            ),
            ticket_types=[],  # Explicitly set to match UI queries
            duration_range=DurationRange(min=0.0, max=0.0),  # Match default duration filter
            page=1,
            items_per_page=max(qa_req.num_tickets * 5, 500),
            sort_by="random",
        )

        if qa_req.agent_template_ids:
            agent_ids_for_filter = list(Agent.objects.filter(agent_template_id__in=qa_req.agent_template_ids).values_list("id", flat=True))
            ticket_filter.agent_ids = agent_ids_for_filter 

        # ------------------------------------------------------------------
        # 3. Fetch tickets from Elasticsearch
        # ------------------------------------------------------------------
        tickets_service = TicketsService()
        if ticket_medium == TicketMedium.VOICE:
            Backend.info(f"Fetching voice tickets with filter: {ticket_filter}")
            fetched_tickets = tickets_service.get_voice_tickets(org_id, ticket_filter).tickets
        elif ticket_medium == TicketMedium.CHAT:
            fetched_tickets = tickets_service.get_chat_tickets(org_id, ticket_filter).tickets
        else:
            fetched_tickets = tickets_service.get_email_tickets(org_id, ticket_filter).tickets

        # ------------------------------------------------------------------
        # 4. Filter & pick eligible tickets
        # ------------------------------------------------------------------
        eligible: list[tuple[object, str]] = []  # (ticket_obj, agent_template_id)
        Backend.info(f"Fetched {len(fetched_tickets)} tickets")

        for t in fetched_tickets:
            ticket_id_val = t.call_id if ticket_medium == TicketMedium.VOICE else t.conversation_id
            # Skip tickets that already have QA records
            if QATicket.objects.filter(org_id=org_id, ticket_id=ticket_id_val, ticket_medium=ticket_medium.value).exists():
                Backend.info(f"Skipping ticket {ticket_id_val} because it already has a QA ticket")
                continue

            try:
                agent_obj = Agent.objects.select_related("agent_template").get(id=t.agent_id)
                agent_template_id = agent_obj.agent_template.id
            except Agent.DoesNotExist:
                Backend.info(f"Skipping ticket {ticket_id_val} because agent {t.agent_id} does not exist")
                continue

            # Skip tickets that contain hallucinations (severity High or Low)
            hallucination_info = getattr(t, "hallucination_beta", None)
            if hallucination_info and getattr(hallucination_info, "severity", None) in {"High", "Low"}:
                Backend.info(
                    f"Skipping ticket {ticket_id_val} due to hallucination severity '{hallucination_info.severity}'")
                continue

            if qa_req.agent_template_ids and agent_template_id not in qa_req.agent_template_ids:
                Backend.info(f"Skipping ticket {ticket_id_val} because agent template {agent_template_id} is not in the list of allowed agent templates")
                continue

            eligible.append((t, agent_template_id))
            if len(eligible) >= qa_req.num_tickets:
                break

        if not eligible:
            return Response({"error": "No eligible tickets found for the given criteria"}, status=404)

        # ------------------------------------------------------------------
        # 5. Distribute tickets & create QA records
        # ------------------------------------------------------------------
        reviewers = qa_req.reviewer_ids
        if not reviewers:
            return Response({"error": "At least one reviewer_id is required"}, status=400)

        org_users_map = {u["user_id"]: u.get("user_name") for u in get_org_users(org_id)}  # type: ignore

        created_ids = []
        for idx, (ticket, agent_template_id) in enumerate(eligible):
            reviewer_id = reviewers[idx % len(reviewers)]
            reviewer_name = org_users_map.get(reviewer_id)

            ticket_id_val = ticket.call_id if ticket_medium == TicketMedium.VOICE else ticket.conversation_id

            qa_ticket = QATicket.objects.create(
                id=f"{QA_TICKET_ID_PREFIX}{uuid.uuid4()}",
                agent_template_id=agent_template_id,
                agent_id=ticket.agent_id,
                ticket_id=ticket_id_val,
                ticket_medium=ticket_medium.value,
                org_id=org_id,
                flagged_by_id=requesting_user_id,
                reviewer_id=reviewer_id,
                reviewer_name=reviewer_name,
                is_giga_only=qa_req.is_giga_only or False,
                assigned_at=timezone.now(),
            )
            created_ids.append(qa_ticket.id)

        Backend.info(f"Auto-assigned {len(created_ids)} QA tickets for org {org_id}")
        return Response({"created_count": len(created_ids), "qa_ticket_ids": created_ids}, status=201)

    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error in auto_assign QA ticket: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_qa_dashboard_view(request):
    """Get or create the hardcoded QA dashboard view.

    Returns the dashboard view ID that can be used with the existing charts service.
    The dashboard is fully controlled on the backend and includes predefined charts for:
    - DWR Unresolved Rate
    - Hallucination Rate
    - QA Tickets Count
    - Latency metrics
    - Sentiment distribution
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_qa_dashboard_view: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    try:
        # Get parameters from request body
        data = json.loads(request.body) if request.body else {}

        # Resolve team for team-scoped dashboard (reads from X-Team-Id header)
        resolved_team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response

        # Get ticket medium (defaults to voice)
        ticket_medium_str = data.get('ticket_medium', 'voice')
        try:
            # TicketMedium enum values are lowercase (voice, chat, email)
            ticket_medium = TicketMedium(ticket_medium_str.lower())
        except ValueError:
            return Response({"error": f"Invalid ticket_medium: {ticket_medium_str}"}, status=400)

        # Create or get existing dashboard view
        qa_view = create_qa_dashboard_view(
            org_id=org_id,
            ticket_medium=ticket_medium,
            team=resolved_team,
        )

        return Response({
            "dashboard_view_id": qa_view.id,
            "name": qa_view.name,
            "ticket_medium": qa_view.ticket_medium,
        }, status=200)

    except Exception as e:
        Backend.error(f"Error creating QA dashboard: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_qa_metrics(request):
    """Get aggregate QA metrics for flag cards.

    Returns counts and percentages for each QA flag type:
    - Hallucinations
    - DWR Unresolved
    - Poor Performance
    - High Latency

    This reuses the same ticket counting logic as charts_service for consistency.
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_qa_metrics: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    try:
        # Get parameters from request body
        data = json.loads(request.body) if request.body else {}

        # Resolve team for team-scoped metrics (reads from X-Team-Id header)
        resolved_team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response

        # Get ticket medium
        ticket_medium_str = data.get('ticket_medium', 'voice')
        try:
            ticket_medium = TicketMedium(ticket_medium_str.lower())
        except ValueError:
            return Response({"error": f"Invalid ticket_medium: {ticket_medium_str}"}, status=400)

        # Get time range with defaults (computed at request time to avoid stale data)
        time_range_data = data.get('time_range', {})

        # Compute default time range at request time (not import time)
        current_time = get_current_timestamp_ms()
        start_time = time_range_data.get('start_time') or (current_time - THREE_MONTHS_IN_MS)
        end_time = time_range_data.get('end_time') or current_time

        time_range = TimeRange(
            start_time=start_time,
            end_time=end_time,
            timezone=time_range_data.get('timezone', 'America/Los_Angeles'),
            lookback=time_range_data.get('lookback')
        )

        # Get agent_template_ids filter if provided
        agent_template_ids = data.get('agent_template_ids')

        # Validate input type
        if agent_template_ids is not None and not isinstance(agent_template_ids, list):
            return Response({"error": "agent_template_ids must be an array"}, status=400)

        # Resolve agent_template_ids to actual agent_ids
        agent_ids = None
        if agent_template_ids and len(agent_template_ids) > 0:
            from agents.models import Agent
            resolved_agent_ids = list(Agent.objects.filter(
                agent_template__id__in=agent_template_ids,
                agent_template__org_id=org_id
            ).values_list('id', flat=True))

            # If no agents found, use sentinel that will never match any real agent ID
            # This naturally returns 0 for all metrics without explicit early return
            agent_ids = resolved_agent_ids if resolved_agent_ids else ["__no_matching_agents__"]

        # Initialize tickets service
        tickets_service = TicketsService()

        # Get total ticket count (base for percentage calculations)
        total_tickets = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
        )

        # Calculate metrics for each flag type
        # Percentages are calculated relative to their complementary categories
        metrics = {}

        # 1. Hallucinations: % of tickets with HIGH severity hallucinations vs tickets checked for hallucinations
        hallucination_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            hallucination_severity=["High"],  # Only High severity
        )
        # Get total tickets that were analyzed for hallucinations (High + Low + None)
        total_hallucination_analyzed = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            hallucination_severity=["High", "Low", "None"],
        )


        # Percentage = High / (High + Low + None)
        metrics['hallucinations'] = {
            'count': hallucination_count,
            'percentage': round((hallucination_count / total_hallucination_analyzed * 100), 1) if total_hallucination_analyzed > 0 else 0,
        }

        # 2. DWR Unresolved: % of definitive unresolved (NO only) vs all DWR responses
        dwr_unresolved_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            dwr_results=["NO"],  # Only definitive "NO" responses
        )
        # Get total tickets with DWR responses (YES + NO + UNCLEAR)
        total_dwr_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            dwr_results=["YES", "NO", "UNCLEAR"],
        )
        # Percentage = NO / (YES + NO + UNCLEAR)
        metrics['dwr_unresolved'] = {
            'count': dwr_unresolved_count,
            'percentage': round((dwr_unresolved_count / total_dwr_count * 100), 1) if total_dwr_count > 0 else 0,
        }

        # 3. Poor Performance: % of poor calls vs all calls
        # For poor performance, we use sentiment (unhappy) OR reasons (transferred/abandoned)
        # We need to count these separately and deduplicate since Elasticsearch doesn't support OR in filters easily
        
        # Count unhappy sentiment tickets
        unhappy_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            sentiments=["unhappy"],
        )

        # Count transferred/abandoned tickets
        poor_reasons_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            reasons=["transferred", "abandoned"],
        )

        # Count tickets that are BOTH unhappy AND transferred/abandoned (to avoid double counting)
        overlap_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            sentiments=["unhappy"],
            reasons=["transferred", "abandoned"],
        )

        # Use inclusion-exclusion principle: A OR B = A + B - (A AND B)
        poor_performance_count = unhappy_count + poor_reasons_count - overlap_count

        # Percentage = poor_performance / total_tickets (compare against all tickets, not just those with sentiment)
        metrics['poor_performance'] = {
            'count': poor_performance_count,
            'percentage': round((poor_performance_count / total_tickets * 100), 1) if total_tickets > 0 else 0,
        }

        # 4. High Latency: % of calls where (llm avg_ttft + tts avg_ttfb) > 2 seconds
        # Count tickets with high latency (use total_tickets from above)
        high_latency_count = tickets_service.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            team_id=resolved_team.id if resolved_team else None,
            agent_ids=agent_ids,
            high_latency=True,
        )

        # Percentage = high_latency / total_tickets
        metrics['high_latency'] = {
            'count': high_latency_count,
            'percentage': round((high_latency_count / total_tickets * 100), 1) if total_tickets > 0 else 0,
        }

        return Response({
            'metrics': metrics,
            'total_tickets': total_tickets,
        }, status=200)

    except Exception as e:
        Backend.error(f"Error getting QA metrics: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

