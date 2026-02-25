from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from auth.utils import auth, get_user_org_info
from notifications.service import NotificationService
from notifications.serializers import NotificationSerializer


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_notifications(request):
    """
    GET /api/notifications

    Query params:
    - is_read: bool (filter by read status)
    - category: str (filter by category)
    - priority: str (filter by priority)
    - limit: int (max results, default 50)
    - offset: int (pagination offset, default 0)

    Returns:
    {
        "notifications": [...],
        "unread_count": N,
        "total": M
    }
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({'error': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = user_org_info['user_id']
    org_id = user_org_info['org_id']

    # Extract query params
    is_read_param = request.GET.get('is_read')
    is_read = None
    if is_read_param is not None:
        is_read = is_read_param.lower() == 'true'

    category = request.GET.get('category')
    priority = request.GET.get('priority')

    # Validate and parse limit and offset
    try:
        limit = int(request.GET.get('limit', 50))
        offset = int(request.GET.get('offset', 0))
    except (ValueError, TypeError):
        return Response(
            {'error': 'limit and offset must be valid positive integers'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if limit <= 0 or offset < 0:
        return Response(
            {'error': 'limit must be positive and offset must be non-negative'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if limit > 200:
        return Response(
            {'error': 'limit must be less than 200'},
            status = status.HTTP_400_BAD_REQUEST
        )

    # Get notifications with total count
    notifications, total = NotificationService.get_user_notifications(
        user_id=user_id,
        org_id=org_id,
        is_read=is_read,
        category=category,
        priority=priority,
        limit=limit,
        offset=offset,
        include_total=True
    )

    # Get unread count
    unread_count = NotificationService.get_unread_count(user_id=user_id, org_id=org_id)

    # Serialize
    serializer = NotificationSerializer(notifications, many=True)

    return Response({
        'notifications': serializer.data,
        'unread_count': unread_count,
        'total': total
    })


@api_view(['POST', 'PATCH'])
@permission_classes([auth.IsUserAuthenticated])
def mark_as_read(request, notification_id):
    """
    POST/PATCH /api/notifications/<notification_id>/mark_as_read

    Mark a single notification as read.
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({'error': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = user_org_info['user_id']
    org_id = user_org_info['org_id']

    success = NotificationService.mark_as_read(
        notification_id=notification_id,
        user_id=user_id,
        org_id=org_id
    )

    if success:
        return Response({'message': 'Notification marked as read'})
    else:
        return Response(
            {'error': 'Notification not found or not accessible'},
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def mark_all_as_read(request):
    """
    POST /api/notifications/mark_all_as_read

    Mark all notifications as read for the user.
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({'error': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = user_org_info['user_id']
    org_id = user_org_info['org_id']

    count = NotificationService.mark_all_as_read(user_id=user_id, org_id=org_id)

    return Response({
        'message': f'{count} notifications marked as read',
        'count': count
    })


@api_view(['DELETE'])
@permission_classes([auth.IsUserAuthenticated])
def dismiss_notification(request, notification_id):
    """
    DELETE /api/notifications/<notification_id>/dismiss

    Dismiss a notification (soft delete).
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({'error': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = user_org_info['user_id']
    org_id = user_org_info['org_id']

    success = NotificationService.dismiss_notification(
        notification_id=notification_id,
        user_id=user_id,
        org_id=org_id
    )

    if success:
        return Response({'message': 'Notification dismissed'})
    else:
        return Response(
            {'error': 'Notification not found or not accessible'},
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_unread_count(request):
    """
    GET /api/notifications/unread_count

    Quick endpoint to get just the unread count (for badge).
    """
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({'error': 'User not found'}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = user_org_info['user_id']
    org_id = user_org_info['org_id']

    count = NotificationService.get_unread_count(user_id=user_id, org_id=org_id)

    return Response({'unread_count': count})