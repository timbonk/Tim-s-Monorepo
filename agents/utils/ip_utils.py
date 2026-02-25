import contextlib
import ipaddress

from fastapi import Request

from logger import GlobalLogger


def get_client_ip(request: Request) -> str | None:
    """Return the originating client IP address from a FastAPI Request.

    Uses X-Forwarded-For header (left-most entry) when present, falling back
    to request.client.host. Strips whitespace. Returns None if unavailable.
    """
    try:
        # log the request headers
        xff = request.headers.get("x-forwarded-for", "")
        # Debug: log full headers for traceability
        with contextlib.suppress(Exception):
            GlobalLogger.info(f"Received headers for IP extraction: {dict(request.headers)}")
        if xff:
            # Standard: comma-separated list, left-most = original client
            ip = xff.split(",")[0].strip()
            if ip:
                return ip
        # Fallback to Starlette client info
        return request.client.host if request.client else None
    except Exception:
        return None

def ip_matches_whitelist(client_ip: str, whitelist: list[str]) -> bool:
    """Return True if client_ip is within any of the whitelist entries.

    whitelist entries can be individual IPs or CIDR blocks (IPv4 or IPv6).
    """
    try:
        ip_obj = ipaddress.ip_address(client_ip)
    except ValueError:
        # Invalid client IP string
        return False

    for pattern in whitelist:
        try:
            if ip_obj in ipaddress.ip_network(pattern, strict=False):
                return True
        except ValueError:
            # Skip invalid pattern
            continue
    return False
