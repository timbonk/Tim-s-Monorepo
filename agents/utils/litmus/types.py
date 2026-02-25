"""Types for Litmus authentication and security."""


from pydantic import BaseModel


class LitmusAuthContext(BaseModel):
    """Authentication context for Litmus requests."""
    is_external: bool  # True if external partner, False if internal jobs service
    org_id: str | None  # Set for external, None for internal

