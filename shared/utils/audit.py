def get_audit_metadata(request) -> dict:
    """Extract audit metadata from request headers."""
    return {
        "ip_address": request.META.get(
            "HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "unknown")
        ),
        "user_agent": request.META.get("HTTP_USER_AGENT", "unknown"),
    }
