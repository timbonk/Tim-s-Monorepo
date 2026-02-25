from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .models import BootstrapKey, hash_token
import json
from datetime import datetime, timezone as dt_timezone
from auth.utils import auth, extract_bearer_token
from accounts.models import WhitelistedIp
import ipaddress
from logger import Backend


def check_ip_whitelist(request, org_id):
    """Check if the client IP is whitelisted for the given organization.
    
    Args:
        request: Django request object
        org_id: Organization ID to check whitelist for
        
    Returns:
        tuple: (is_allowed: bool, error_message: str or None)
    """
    # Extract client IP from X-Forwarded-For or remote addr
    xff = request.headers.get("X-Forwarded-For", request.headers.get("x-forwarded-for", ""))
    Backend.info(f"[check_ip_whitelist] X-Forwarded-For: {xff}")

    # Extract IP and strip port if present
    # Use rightmost IP to prevent spoofing (leftmost can be forged by client)
    client_ip = xff.split(",")[-1].strip() if xff else request.META.get("REMOTE_ADDR")
    if client_ip and ":" in client_ip:
        # Handle both IPv4 and IPv6 with ports
        if client_ip.startswith("[") and "]:" in client_ip:
            # IPv6 with port: [2001:db8::1]:8080 -> 2001:db8::1
            client_ip = client_ip.split("]:")[0][1:]  # Remove [ and split on ]:
        elif client_ip.count(":") == 1:
            # IPv4 with port: 107.131.120.43:61420 -> 107.131.120.43
            client_ip = client_ip.split(":")[0]

    Backend.info(f"[check_ip_whitelist] Extracted client IP: {client_ip}")

    # Check if IP whitelist is enabled for this org
    wl_entry = WhitelistedIp.objects.filter(org_config__org_id=org_id).first()
    if not wl_entry or not wl_entry.enabled:
        return True, None  # Whitelist not enabled, allow all IPs

    def ip_allowed(ip_str: str, patterns: list[str]) -> bool:
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except:
            return False
        for p in patterns:
            try:
                if ip_obj in ipaddress.ip_network(p, strict=False):
                    return True
            except:
                continue
        return False

    if ip_allowed(client_ip, wl_entry.ips):
        return True, None
    else:
        return False, "ip_not_whitelisted"


@csrf_exempt
@require_POST
def rotate_key(request):
    """Exchange a bootstrap key for a new Org API key.

    Headers:
        Authorization: Bearer <bootstrap_token>

    Body (JSON): { "expires_in_seconds": 2592000 }
    """

    try:
        auth_header = request.headers.get("Authorization", "")
        token = extract_bearer_token(auth_header)
        
        if not token:
            return JsonResponse({"error": "Missing Authorization header"}, status=401)
        
        token_hash = hash_token(token)

        # Get bootstrap key
        bk = BootstrapKey.objects.get(token_hash=token_hash)

        # ------------------------------------------------------
        # Enforce Org-level IP whitelist (if enabled)
        # ------------------------------------------------------
        is_allowed, error_msg = check_ip_whitelist(request, bk.org_id)
        if not is_allowed:
            return JsonResponse({"error": error_msg}, status=401)

        if bk.consumed:
            return JsonResponse({"error": "bootstrap_key_consumed"}, status=403)
        if bk.is_expired():
            return JsonResponse({"error": "bootstrap_key_expired"}, status=403)

        # Parse request body
        body = json.loads(request.body.decode() or "{}")

        # Validate and normalize `expires_in_seconds`
        expires_in_raw = body.get("expires_in_seconds", 30 * 24 * 60 * 60)
        expires_in = int(expires_in_raw)

        if expires_in <= 0:
            return JsonResponse({"error": "expires_in_seconds must be > 0"}, status=400)

        # Cap at 60 days
        expires_in = min(expires_in, 60 * 24 * 60 * 60)  # 60 days max
        expires_at_seconds = int(datetime.now(dt_timezone.utc).timestamp()) + expires_in

        # Create API key
        result = auth.create_api_key(
            org_id=bk.org_id,
            expires_at_seconds=expires_at_seconds,
        )

        # mark consumed
        # bk.consumed = True
        # bk.save(update_fields=["consumed"])

        return JsonResponse(
            {
                "api_key_id": result["api_key_id"],
                "api_key_token": result["api_key_token"],
                "expires_at_seconds": expires_at_seconds,
            }
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
