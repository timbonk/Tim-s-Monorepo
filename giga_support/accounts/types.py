from typing import List, Optional

from pydantic import BaseModel, Field
from services.types import TicketMedium


class ArchivalConfig(BaseModel):
    """Where conversation artifacts (audio, transcripts, etc.) are archived for an organisation"""
    bucket_name: str = Field(..., description="Destination bucket name in the client's account")
    path_prefix: str = Field("", description="Optional folder prefix inside the bucket, e.g. 'archival/'")
    chat_path_prefix: Optional[str] = Field(
        None,
        description="Optional folder prefix for chat sessions. Falls back to path_prefix if not set."
    )
    role_arn: Optional[str] = Field(
        None,
        description="ARN of the IAM role we should assume when writing to the bucket (if applicable)"
    )
    external_id: Optional[str] = Field(
        None,
        description="External ID to use when assuming the customer's cross-account role",
    )
    kms_key_arn: Optional[str] = Field(
        None,
        description="KMS key ARN for the bucket"
    )
    is_active: bool = Field(False, description="Whether this archival target is currently in use")

class OrgConfigData(BaseModel):
    """Pydantic model for organization configuration data"""
    ticket_mediums: List[str] = Field(
        default_factory=lambda: [TicketMedium.VOICE.value, TicketMedium.CHAT.value],
        description="List of allowed ticket mediums for this organization"
    )
    is_beta: bool = Field(
        default=False,
        description="Whether this organization is in beta or not"
    )
    is_amazon_connect: bool = Field(
        default=False,
        description="Whether this organization is using amazon connect or not"
    )
    is_insights_enabled: bool = Field(
        default=False,
        description="Whether this organization has the insights functionality enabled"
    )
    is_user_journey_enabled: bool = Field(
        default=False,
        description="Whether the user journey feature is enabled for this organization"
    )
    # Feature flag to enable Policies → Markdown export in UI
    is_policies_markdown_export_enabled: bool = Field(
        default=False,
        description="Enable Policies markdown export (SOP download)"
    )
    logo_url: Optional[str] = Field(
        None,
        description="URL for the organization's logo in the public-logos-gigaml bucket"
    )
    archival_configs: Optional[List[ArchivalConfig]] = Field(
        None,
        description="List of archival storage configurations for this organization"
    )
    atlas_template_id: Optional[str] = Field(
        None,
        description="Persisted AgentTemplate ID for internal Atlas; None until provisioned"
    )
    atlas_secret: Optional[str] = Field(
        None,
        description="Per-org Atlas bearer secret for server-to-server Tools auth"
    )

    # You can add custom validators if needed
    def validate_ticket_mediums(self) -> bool:
        """Validate that all ticket mediums are valid"""
        return all(medium in TicketMedium for medium in self.ticket_mediums)


class TwilioOrgConfig(BaseModel):
    """Twilio configuration stored per organization (identifiers plus secret references).

    Only identifiers are stored directly; secrets are stored in AWS Secrets Manager and
    referenced here by name/ARN.
    """
    friendly_name: str = Field(
        ..., description="Friendly name for the subaccount"
    )
    subaccount_sid: Optional[str] = Field(
        None, description="Twilio Subaccount SID for this org"
    )
    auth_token_secret_name: Optional[str] = Field(
        None, description="Secrets Manager name/ARN holding the subaccount Auth Token"
    )
    messaging_service_sid: Optional[str] = Field(
        None, description="Messaging Service SID used for SMS in this subaccount"
    )
    sip_trunk_sid: Optional[str] = Field(
        None, description="Elastic SIP Trunk SID created in this subaccount"
    )
    termination_domain: Optional[str] = Field(
        None, description="Twilio trunk termination SIP domain for this subaccount"
    )

class Organization(BaseModel):
    """Pydantic model for organization"""
    org_id: str = Field(..., description="Unique identifier for the organization")
    config_data: OrgConfigData = Field(
        default_factory=OrgConfigData,
        description="Configuration data for the organization"
    )

class TimeRange(BaseModel):
    """Time range for filtering data"""
    from_date: int = Field(..., description="Start time in epoch milliseconds")
    to_date: int = Field(..., description="End time in epoch milliseconds")

class ChartFilter(BaseModel):
    """Filter parameters for charts"""
    ticket_medium: str = Field(..., description="Type of ticket medium (voice, chat, email)")
    time_range: TimeRange = Field(..., description="Time range for the data")
    ticket_types: Optional[List[str]] = Field(None, description="Optional list of ticket types to filter by")

class TeamMember(BaseModel):
    """Represents a team member with their details"""
    user_id: str = Field(..., description="PropelAuth user ID")
    user_name: Optional[str] = Field(None, description="User display name")
    user_email: Optional[str] = Field(None, description="User email address")
    created_at: str = Field(..., description="ISO timestamp when user joined the team")
    team_name: str = Field(..., description="Name of the team")
    team_id: str = Field(..., description="UUID of the team")

class SessionTeamInfo(BaseModel):
    """Team information for user session context"""
    default_team_id: Optional[str] = Field(None, description="ID of the default team")
    default_team_name: str = Field(..., description="Name of the default team")
    available_teams: List['AvailableTeam'] = Field(default_factory=list, description="Teams user can access")

class AvailableTeam(BaseModel):
    """Basic team information for team selection"""
    id: str = Field(..., description="Team UUID")
    name: str = Field(..., description="Team name")
    description: str = Field("", description="Team description")
    is_default: bool = Field(False, description="Whether this is the default team")
    member_count: int = Field(0, description="Number of team members")
    created_at: Optional[str] = Field(None, description="ISO timestamp when team was created")
    git_sync_enabled: bool = Field(False, description="Whether git sync is enabled for this team")

# Forward reference resolution
SessionTeamInfo.model_rebuild()
