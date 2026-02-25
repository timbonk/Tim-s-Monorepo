from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from auth.utils import auth, get_user_org_info
from agents.models import AgentTemplate, AgentTemplateChangeLog
from agents.serializers import ChangeLogSerializer
from agents.types.base_types import ChangeLogEventType

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_change_logs(request):
    """Return paginated changelog entries for a template."""
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)

    data = request.data
    template_id = data.get('agent_template_id')
    if not template_id:
        return JsonResponse({"error": "agent_template_id is required"}, status=400)

    # Ensure that the requested template belongs to the user's organization
    try:
        template = AgentTemplate.objects.get(id=template_id, org_id=user_info['org_id'])
    except AgentTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    # Validate pagination parameters
    try:
        page = int(data.get('page', 1))
        items_per_page = int(data.get('items_per_page', 20))
        if page < 1 or items_per_page < 1:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid pagination parameters"}, status=400)

    logs_qs = AgentTemplateChangeLog.objects.filter(agent_template=template).order_by('-created_at')
    total = logs_qs.count()
    start = (page - 1) * items_per_page
    end = start + items_per_page
    logs = logs_qs[start:end]

    serializer = ChangeLogSerializer(logs, many=True)
    return JsonResponse({
        "change_logs": serializer.data,
        "pagination": {
            "total": total,
            "page": page,
            "items_per_page": items_per_page,
            "total_pages": -(-total // items_per_page),  # ceil division
            "has_next": page * items_per_page < total,
            "has_previous": page > 1
        }
    }, status=200)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def add_change_log(request):
    """Create a MANUAL_NOTE changelog entry (write-access users)."""
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)

    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid"}, status=400)

    data = request.data
    template_id = data.get('agent_template_id')
    title = data.get('title')
    body = data.get('body', '')
    full_name = data.get('full_name')

    if not template_id or not title or not full_name:
        return JsonResponse({"error": "agent_template_id, title and full_name are required"}, status=400)

    try:
        template = AgentTemplate.objects.get(id=template_id, org_id=user_info['org_id'])
    except AgentTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    entry = AgentTemplateChangeLog.objects.create(
        agent_template=template,
        event_type=ChangeLogEventType.MANUAL_NOTE,
        title=title,
        body=body,
        created_by_id=user_info['user_id'],
        created_by_name=full_name,
    )
    return JsonResponse(ChangeLogSerializer(entry).data, status=201) 