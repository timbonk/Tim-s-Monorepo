import json

from auth.utils import auth
from django.http import JsonResponse
from logger import Backend
from rest_framework.decorators import api_view, permission_classes

from analytics.models import TalkToStatsProfile
from analytics.views import get_user_org_info


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_talk_to_stats_profile(request):
    """
    Get the user's talk-to-stats profile rules
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']
        if not org_id:
            return JsonResponse({'error': 'Organization ID not found'}, status=400)

        # Get the user ID from the authenticated user
        user_id = request.propelauth_user.user_id
        if not user_id:
            return JsonResponse({'error': 'User ID not found'}, status=400)      

        try:
            profile = TalkToStatsProfile.objects.get(org_id=org_id, user_id=user_id)
            return JsonResponse({
                'rules': profile.rules,
                'created_at': profile.created_at,
                'updated_at': profile.updated_at
            })
        except TalkToStatsProfile.DoesNotExist:
            return JsonResponse({'rules': '', 'message': 'No profile found'}, status=404)
    except Exception as e:
        Backend.error(f"Error getting talking with stats profile: {str(e)}")
        return JsonResponse({'error': 'An error occurred while getting talking with stats profile'}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_update_talk_to_stats_profile(request):
    """
    Create or update the user's talk-to-stats profile rules
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']
        if not org_id:
            return JsonResponse({'error': 'Organization ID not found'}, status=400)

        # Get the user ID from the authenticated user
        user_id = request.propelauth_user.user_id
        if not user_id:
            return JsonResponse({'error': 'User ID not found'}, status=400) 
        
        # Get the rules from the request body
        body = json.loads(request.body)
        rules = body.get('rules', '')
        
        if not rules:
            return JsonResponse({'error': 'Rules are required'}, status=400)
        
        # Create or update the profile
        profile, created = TalkToStatsProfile.objects.update_or_create(
            org_id=org_id,
            user_id=user_id,
            defaults={'rules': rules}
        )
        
        return JsonResponse({
            'rules': profile.rules,
            'created_at': profile.created_at,
            'updated_at': profile.updated_at,
            'created': created
        }, status=201 if created else 200)
    except Exception as e:
        Backend.error(f"Error creating or updating talk with stats: {str(e)}")
        return JsonResponse({'error': 'An error occurred while creating or updating talk with stats'}, status=500)


@api_view(['DELETE'])
@permission_classes([auth.IsUserAuthenticated])
def delete_talk_to_stats_profile(request):
    """
    Delete the user's talk-to-stats profile
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']
        if not org_id:
            return JsonResponse({'error': 'Organization ID not found'}, status=400)

        # Get the user ID from the authenticated user
        user_id = request.propelauth_user.user_id
        if not user_id:
            return JsonResponse({'error': 'User ID not found'}, status=400) 
        
        if not org_id:
            return JsonResponse({'error': 'Organization ID not found'}, status=400)
        
        try:
            profile = TalkToStatsProfile.objects.get(org_id=org_id, user_id=user_id)
            profile.delete()
            return JsonResponse({'message': 'Profile deleted successfully'})
        except TalkToStatsProfile.DoesNotExist:
            return JsonResponse({'error': 'Profile not found'}, status=404)
    except Exception as e:
        Backend.error(f"Error deleting talk with stats profile: {str(e)}")
        return JsonResponse({'error': 'An error occurred while deleting talk with stats profile'}, status=500)