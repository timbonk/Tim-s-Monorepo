from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from .service import IntegrationsService
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned
from accounts.permissions import require_service_auth


@api_view(['GET'])
@permission_classes([require_service_auth({'agents'})])
def get_all_webhook_configs_no_auth(request):
    try:
        org_id = request.query_params.get('org_id')
        environment = request.query_params.get('environment')
        webhook_configs = IntegrationsService.get_all_webhook_configs(org_id=org_id, environment=environment)
        return Response(webhook_configs)

    except ObjectDoesNotExist as e:
        return Response({"error": str(e)}, status=404)
    except MultipleObjectsReturned as e:
        return Response({"error": str(e)}, status=400)
    except Exception as e:
        return Response({"error": str(e)}, status=500)
