
from pydantic import BaseModel, Field


class ResolvedSlackRoute(BaseModel):
    """Typed response for resolving Slack routing and credentials.

    Mirrors the response from policy backend `/external/slack/resolve_route`.
    """

    org_id: str = Field(description="Organization ID the Slack workspace belongs to")
    team_id: str = Field(description="Slack team ID")
    channel_id: str = Field(description="Slack channel ID being routed")
    bot_access_token: str = Field(description="Bot access token to call Slack Web API")
    bot_user_id: str | None = Field(None, description="Bot user ID for mention stripping, if available")
    agent_template_id: str = Field(description="Agent template ID configured for this route")
    effective_agent_id: str | None = Field(
        None,
        description=(
            "Effective agent version ID to run. If not pinned, this will be the template's live version"
        ),
    )
