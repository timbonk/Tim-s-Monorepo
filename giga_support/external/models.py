from decimal import Decimal
import uuid

from django.db import models
from django.db.models import Q
from django.utils.functional import cached_property

def get_default_uuid():
    return uuid.uuid4()


class DomainProvider(models.TextChoices):
    RESEND = "resend", "Resend"
    # Future providers can be added here (e.g., mailgun, sendgrid)


class Domain(models.Model):
    """Sender domain managed through an external email provider (Resend for now)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_id = models.UUIDField(db_index=True)
    team_id = models.UUIDField(null=True, blank=True, db_index=True)
    name = models.CharField(max_length=255)
    provider = models.CharField(
        max_length=32, choices=DomainProvider.choices, default=DomainProvider.RESEND
    )
    provider_domain_id = models.CharField(max_length=255, null=True, blank=True)

    region = models.CharField(max_length=32, default="us-east-1")
    status = models.CharField(max_length=64, default="not_started")
    records = models.JSONField(default=list)
    capabilities = models.JSONField(default=dict)
    custom_return_path = models.CharField(max_length=255, null=True, blank=True)
    receiving_mx = models.CharField(max_length=255, null=True, blank=True)

    verified_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "external_domain"
        constraints = [
            # Org-wide domains (team_id is NULL)
            models.UniqueConstraint(
                fields=["org_id", "name", "provider"],
                condition=Q(team_id__isnull=True, deleted_at__isnull=True),
                name="uniq_domain_org_no_team_active",
            ),
            # Team-scoped domains (team_id present)
            models.UniqueConstraint(
                fields=["org_id", "team_id", "name", "provider"],
                condition=Q(team_id__isnull=False, deleted_at__isnull=True),
                name="uniq_domain_org_team_active",
            ),
        ]
        indexes = [
            models.Index(fields=["org_id", "provider"], name="domain_org_provider_idx"),
            models.Index(fields=["org_id", "team_id"], name="domain_org_team_idx"),
        ]

    def __str__(self):
        return f"{self.name} ({self.provider})"

class SlackAuthInfo(models.Model):
    """Stores bot-level OAuth credentials for a Slack installation."""
    # Organisation that owns this Slack installation (exactly one per org)
    org_id = models.UUIDField(unique=True)
    # User who performed the install – helpful for audits/token rotations
    user_id = models.UUIDField()

    # Bot tokens start with "xoxb-...".
    bot_access_token = models.CharField(max_length=255)

    # Optional – may be useful later, but no longer auto-created on install.
    channel_id = models.CharField(max_length=255, null=True, blank=True)

    # Workspace identification
    team_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    enterprise_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    team_name = models.CharField(max_length=255, null=True, blank=True)
    team_domain = models.CharField(max_length=255, null=True, blank=True)
    bot_user_id = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = 'external_slack_auth_info'
        constraints = [
            models.UniqueConstraint(fields=['org_id'], name='one_slack_install_per_org')
        ]

    def __str__(self):
        return f"Slack Auth for org {self.org_id}"


# Store Zendesk OAuth data per org/user for ticket sync.
class ZendeskAuthInfo(models.Model):
    user_id = models.UUIDField(default=get_default_uuid)
    org_id = models.UUIDField(default=get_default_uuid)
    subdomain = models.CharField(max_length=255)
    access_token = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_sync_enabled = models.BooleanField(default=False)

    class Meta:
        db_table = "external_zendesk_auth_info"

    def __str__(self):
        return f"Zendesk Auth for user {self.user_id}"


class SlackRouting(models.Model):
    """Maps a Slack workspace/channel to an agent selection.

    Rules:
    - `agent_template` is always present (FK to agents.AgentTemplate)
    - If `agent` (specific version) is set, use it; otherwise use the
      template's `live_version` at runtime.
    - `channel_id` null → default route for the workspace (team)
    - Per-channel route takes precedence over default route.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # tenancy / workspace
    org_id = models.CharField(max_length=100, db_index=True)
    team_id = models.CharField(max_length=64, db_index=True)

    # scope within workspace
    channel_id = models.CharField(max_length=128, null=True, blank=True, db_index=True)
    channel_name = models.CharField(max_length=255, blank=True, default="")

    # target selection
    agent_template = models.ForeignKey(
        'agents.AgentTemplate', on_delete=models.CASCADE, related_name='slack_routes'
    )
    # Optional pinned version; if null, use template.live_version at runtime
    agent = models.ForeignKey(
        'agents.Agent', on_delete=models.SET_NULL, null=True, blank=True, related_name='slack_routes'
    )

    # bookkeeping
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'external_slack_routing'
        indexes = [
            models.Index(fields=["org_id", "team_id"], name="slackroute_org_team_idx"),
            models.Index(fields=["team_id", "channel_id"], name="slackroute_team_channel_idx"),
        ]
        constraints = [
            # Only one route per channel
            models.UniqueConstraint(
                fields=["team_id", "channel_id"], name="unique_slack_route_per_channel"
            ),
            # At most one default route per workspace (when channel_id is NULL)
            models.UniqueConstraint(
                fields=["team_id"],
                condition=models.Q(channel_id__isnull=True),
                name="unique_default_slack_route_per_team",
            ),
        ]

    def __str__(self):
        scope = self.channel_id or "<workspace-default>"
        return f"SlackRoute(team={self.team_id}, scope={scope}) → template={self.agent_template_id} agent={getattr(self.agent, 'id', None)}"


class EmailRouting(models.Model):
    """Maps an inbound email address to a specific agent selection."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # tenancy
    org_id = models.UUIDField(db_index=True)
    team = models.ForeignKey(
        'accounts.Team', on_delete=models.SET_NULL, null=True, blank=True, related_name='email_routes'
    )

    # domain (must belong to same org/team scope)
    domain = models.ForeignKey('external.Domain', on_delete=models.CASCADE, related_name='email_routes')

    # routing key (unique per domain via Meta constraint)
    email = models.CharField(max_length=255)

    # target selection
    agent_template = models.ForeignKey(
        'agents.AgentTemplate', on_delete=models.CASCADE, related_name='email_routes'
    )
    # Optional pinned version; if null, use template.live_version at runtime
    agent = models.ForeignKey(
        'agents.Agent', on_delete=models.SET_NULL, null=True, blank=True, related_name='email_routes'
    )

    # Reply identity
    # Note: from_address is not currently exposed in UI; replies use the inbound email's to address
    from_address = models.CharField(max_length=255, blank=True, default="")
    from_name = models.CharField(max_length=255, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'external_email_routing'
        indexes = [
            models.Index(fields=["org_id"], name="emailroute_org_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["domain", "email"], name="uniq_email_per_domain"),
        ]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @cached_property
    def effective_agent_id(self):
        try:
            if self.agent_id:
                return str(self.agent_id)
            live = getattr(self.agent_template, "live_version", None)
            return str(live.id) if live else None
        except Exception:
            return None

    def __str__(self):
        return f"EmailRoute({self.email}) → template={self.agent_template_id} agent={getattr(self.agent, 'id', None)}"
