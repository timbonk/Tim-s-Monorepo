"""
Session Analysis Utilities

Skip logic and helper functions for session analysis.
"""


from agents.base.session_analysis.constants import BLOCKED_ORG_IDS, LITMUS_SESSION_PREFIX


def should_skip_session_analysis(
    session_id: str,
    org_id: str | None = None,
) -> str | None:
    """
    Check if session analysis should be skipped.

    Centralized skip logic for both voice and chat.

    Args:
        session_id: The session/conversation ID
        org_id: The organization ID (optional)

    Returns:
        Reason string if should skip, None otherwise.
    """
    if session_id.startswith(LITMUS_SESSION_PREFIX):
        return f"litmus_session:{session_id}"

    if org_id and org_id in BLOCKED_ORG_IDS:
        return f"blocked_org:{org_id}"

    return None

