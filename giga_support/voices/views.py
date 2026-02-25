from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from .models import Voice
from .serializers import VoiceSerializer
from rest_framework import status
import traceback
from logger import Backend
from auth.utils import auth, get_user_org_info
import json

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_voices(request):
    """
    Get a list of available voices with optional filtering.
    User's organization determines which voices are visible (org-specific + public).

    Available filters:
    - provider: Filter by voice provider (elevenlabs, openai, etc.)
    - gender: Filter by gender (male, female)
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User organization not found"}, status=status.HTTP_401_UNAUTHORIZED)
        org_id = user_org_info.get('org_id')

        data: dict = json.loads(request.body)

        # Extract filter parameters
        gender = data.get('gender')

        # Start with active voices
        queryset = Voice.objects.filter(is_active=True)

        if gender:
            queryset = queryset.filter(gender=gender)

        # Handle organization filtering based on authenticated user
        if org_id:
            # Show voices for this org and system voices (where org_id is null)
            queryset = queryset.filter(org_id=org_id) | queryset.filter(org_id__isnull=True)
        else:
            # Only show system voices (available to all customers)
            queryset = queryset.filter(org_id__isnull=True)

        serializer = VoiceSerializer(queryset, many=True)

        Backend.info(f"Retrieved {len(queryset)} voices for org_id={org_id} with filters: gender={gender}")
        return Response(serializer.data)

    except Exception as e:
        Backend.error(f"Error retrieving voices: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": "Internal server error"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
