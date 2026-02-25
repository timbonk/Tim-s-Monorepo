import uuid

from analytics.prompts.transfer_summary import TRANSFER_SUMMARY_PROMPT
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import models, transaction
from django.db.models import Q, UniqueConstraint
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from logger import Backend
from services.types import TicketMedium

from accounts.defaults import get_default_memory_config

from .constants import DEFAULT_TEAM_DESCRIPTION, DEFAULT_TEAM_NAME
from .types import OrgConfigData


class OrgConfig(models.Model):
    """Configuration settings for an organization"""
    org_id = models.CharField(max_length=100, db_index=True, unique=True)
    # Store configuration as JSON in a text field for flexibility
    config_data = models.JSONField(default=dict)
    # Twilio per-org configuration (identifiers and secret references)
    twilio_config = models.JSONField(default=dict, null=True, blank=True)
    # GitHub App installation - stores secret key name, not the value
    # e.g., "GITHUB_INSTALLATION_ID_<org_id>" → fetched via get_secret()
    # If null, falls back to default GITHUB_APP_INSTALLATION_ID
    github_installation_id_secret_name = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text="Secret key name for org-specific GitHub App installation ID (e.g., GITHUB_INSTALLATION_ID_<org_id>)"
    )
    # Add default team ID for fallback
    
    def __str__(self):
        return f"Config for {self.org_id}"
    
    def get_config(self, key, default=None):
        """Get a specific configuration value"""
        return self.config_data.get(key, default)
    
    def set_config(self, key, value):
        """Set a specific configuration value"""
        self.config_data[key] = value
        self.save()
    
    def get_all_configs(self):
        """Get all configuration values"""
        return self.config_data
    
    @property
    def ticket_mediums(self):
        """Get the allowed ticket mediums for this organization"""
        config = OrgConfigData.model_validate(self.config_data)
        return config.ticket_mediums
    
    @property
    def is_beta(self):
        """Check if this organization is in beta"""
        config = OrgConfigData.model_validate(self.config_data)
        return config.is_beta

    @property
    def is_amazon_connect(self):
        """Check if this organization is using amazon connect"""
        config = OrgConfigData.model_validate(self.config_data)
        return config.is_amazon_connect

    @property
    def is_insights_enabled(self):
        """Check if this organization has insights enabled"""
        config = OrgConfigData.model_validate(self.config_data)
        return config.is_insights_enabled

    @property
    def is_user_journey_enabled(self):
        """Check if the user journey feature is enabled for this organization"""
        config = OrgConfigData.model_validate(self.config_data)
        return config.is_user_journey_enabled

    @property
    def atlas_template_id(self):
        """Persisted Atlas AgentTemplate ID for this org (None by default)."""
        config = OrgConfigData.model_validate(self.config_data)
        return getattr(config, 'atlas_template_id', None)

    @atlas_template_id.setter
    def atlas_template_id(self, value):
        if value is not None and not isinstance(value, str):
            raise ValueError("atlas_template_id must be a string or None")
        self.set_config('atlas_template_id', value)

    @property
    def atlas_secret(self) -> str | None:
        """Opaque per-org secret used for server-to-server Atlas Tools auth.

        If missing or empty, auto-generate a UUID, persist it, and return it.
        """
        data = self.config_data or {}
        value = data.get('atlas_secret')
        # Backfill on read if missing/empty, guarded by a row lock to prevent races
        if not value:
            with transaction.atomic():
                locked = OrgConfig.objects.select_for_update().get(pk=self.pk)
                ldata = locked.config_data or {}
                current = ldata.get('atlas_secret')
                if not current:
                    current = str(uuid.uuid4())
                    ldata['atlas_secret'] = current
                    locked.config_data = ldata
                    locked.save(update_fields=['config_data'])
                # Keep current instance in sync with persisted state
                self.config_data = locked.config_data
                return current

        return value

    @atlas_secret.setter
    def atlas_secret(self, value: str | None) -> None:
        if value is not None and not isinstance(value, str):
            raise ValueError("atlas_secret must be a string or None")
        self.set_config('atlas_secret', value)

    @ticket_mediums.setter
    def ticket_mediums(self, mediums):
        """Set the allowed ticket mediums for this organization"""
        # Create a temporary config to validate the mediums
        temp_config = OrgConfigData(ticket_mediums=mediums)
        if not temp_config.validate_ticket_mediums():
            raise ValueError("Invalid ticket medium values")
        self.set_config('ticket_mediums', mediums)

    @is_beta.setter
    def is_beta(self, value):
        """Set the beta status for this organization"""
        if not isinstance(value, bool):
            raise ValueError("is_beta must be a boolean value")
        self.set_config('is_beta', value)

    @is_amazon_connect.setter
    def is_amazon_connect(self, value):
        """Set the amazon connect status for this organization"""
        if not isinstance(value, bool):
            raise ValueError("is_amazon_connect must be a boolean value")
        self.set_config('is_amazon_connect', value)

    @is_insights_enabled.setter
    def is_insights_enabled(self, value):
        """Set the insights enabled status for this organization"""
        if not isinstance(value, bool):
            raise ValueError("is_insights_enabled must be a boolean value")
        self.set_config('is_insights_enabled', value)

    @is_user_journey_enabled.setter
    def is_user_journey_enabled(self, value):
        """Set the user journey feature flag for this organization"""
        if not isinstance(value, bool):
            raise ValueError("is_user_journey_enabled must be a boolean value")
        self.set_config('is_user_journey_enabled', value)
    
    def has_ticket_medium(self, medium):
        """Check if a specific ticket medium is allowed for this organization"""
        return medium in self.ticket_mediums
    
    @classmethod
    def get_default_config(cls):
        """Get or create a default configuration"""
        default_config_data = OrgConfigData(
            ticket_mediums=[TicketMedium.VOICE.value, TicketMedium.CHAT.value],
            is_beta=False,
            is_amazon_connect=False,
            is_insights_enabled=False,
            is_user_journey_enabled=False,
            is_policies_markdown_export_enabled=False,
        )
        
        default_config, created = cls.objects.get_or_create(
            org_id="default",
            defaults={'config_data': default_config_data.model_dump()}
        )
        
        # Ensure config_data has all required fields even if the object already existed
        if not created:
            current_config = OrgConfigData.model_validate(default_config.config_data)
            # Ensure both voice and chat are present in the default config only when missing entirely
            if not current_config.ticket_mediums:
                current_config.ticket_mediums = [TicketMedium.VOICE.value, TicketMedium.CHAT.value]
            if current_config.is_beta is None:
                current_config.is_beta = False
            if current_config.is_amazon_connect is None:
                current_config.is_amazon_connect = False
            if current_config.is_insights_enabled is None:
                current_config.is_insights_enabled = False
            if current_config.is_user_journey_enabled is None:
                current_config.is_user_journey_enabled = False
                
            default_config.config_data = current_config.model_dump()
            default_config.save()
        
        return default_config

    @property
    def default_team(self):
        """Get the default team for this organization (computed)."""
        return Team.objects.filter(org_id=self.org_id, is_default=True).first()

class Profile(models.Model):
    #profile for a single user 
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    # Link to organization configuration
    org_config = models.ForeignKey(OrgConfig, on_delete=models.SET_NULL, null=True, blank=True)
    
    def get_config(self, key, default=None):
        """Get a configuration value for this user's organization"""
        if self.org_config:
            return self.org_config.get_config(key, default)
        # If no org config is set, use the default config
        return OrgConfig.get_default_config().get_config(key, default)
    
    @property
    def ticket_mediums(self):
        """Get the allowed ticket mediums for this user's organization"""
        if self.org_config:
            return self.org_config.ticket_mediums
        # If no org config is set, use the default config
        return OrgConfig.get_default_config().ticket_mediums
    
    def has_ticket_medium(self, medium):
        """Check if a specific ticket medium is allowed for this user's organization"""
        if self.org_config:
            return self.org_config.has_ticket_medium(medium)
        # If no org config is set, use the default config
        return OrgConfig.get_default_config().has_ticket_medium(medium)
    
def get_memory_id():
    return f"memory_{str(uuid.uuid4())}"

class MemoryConfig(models.Model):
    """
    Configuration for the memories we need to store per user calling any of the ORG agents.
    Can be set at org-level (agent_id=None) or agent-level (agent_id set).
    Agent-level config takes priority over org-level config.
    """
    org_id = models.CharField(max_length=100)
    agent_id = models.CharField(max_length=100, null=True, blank=True)
    agent_template_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    enabled = models.BooleanField(default=False)
    memory_config = models.JSONField(default=get_default_memory_config)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["org_id", "agent_id"],
                condition=Q(agent_id__isnull=False),
                name="memoryconfig_org_agent_unique",
            ),
            UniqueConstraint(
                fields=["org_id"],
                condition=Q(agent_id__isnull=True),
                name="memoryconfig_org_only_unique",
            ),
        ]
        
class Memory(models.Model):
    """
    Memory for a single user calling any of the ORG agents
    """
    memory_config = models.ForeignKey(MemoryConfig, on_delete=models.CASCADE)
    memory_data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    end_user_id = models.CharField(max_length=100) #can be phone number etc
    id = models.CharField(primary_key=True, default=get_memory_id, editable=False)

@receiver(post_save, sender = User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user = instance)

@receiver(post_save, sender = User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()

# ---------------------------------------------------------------------------
# Signals to create default Insights when a new OrgConfig is created
# ---------------------------------------------------------------------------

@receiver(post_save, sender=OrgConfig)
def create_default_insights_for_org(sender, instance: 'OrgConfig', created, **kwargs):
    """Ensure each org has baseline Resolution Rate Improvement insights."""

    if not created:
        return

    try:
        from analytics.models import Insight  # local import to avoid circular deps

        description = (
            "Insight template that surfaces opportunities to reduce transfers "
            "and increase first-contact resolution by analysing transferred tickets."
        )

        mediums = instance.ticket_mediums or [TicketMedium.CHAT.value]

        for medium in mediums:
            Insight.objects.update_or_create(
                org_id=instance.org_id,
                name=f"Resolution Rate Improvement ({medium.capitalize()})",
                ticket_medium=medium,
                defaults={
                    "description": description,
                    "ticket_filter_config": {
                        "type": "static",
                        "elastic_filter": {"status": ["transferred"]},
                    },
                    "sample_size": 3000,
                    "is_active": True,
                    "run_period": "daily",
                    "objective": "How to decrease the transfer rate",
                    "summarization_prompt": TRANSFER_SUMMARY_PROMPT,
                    "improvement_direction": "decrease",
                },
            )
    except Exception as exc:  # pylint: disable=broad-except
        # Avoid blocking org creation on insight errors
        Backend.error(
            f"Failed to create default insights for org {instance.org_id}: {exc}"
        )


@receiver(post_save, sender=OrgConfig)
def provision_twilio_for_new_org(sender, instance: 'OrgConfig', created, **kwargs):
    """Auto-provision Twilio subaccount resources for a new org (best-effort).

    Runs only on creation; logs errors without blocking org creation.
    """
    if not created:
        return

    # Skip if Twilio is already provisioned for this org
    existing_twilio = instance.twilio_config or {}
    if existing_twilio.get("subaccount_sid"):
        Backend.info(
            f"Skipping Twilio provisioning for org {instance.org_id}: already has subaccount_sid"
        )
        return

    try:
        # Lazy import to avoid circulars
        from services.twilio_service import TwilioOrgProvisioner

        provisioner = TwilioOrgProvisioner()
        provisioner.bootstrap(org_config=instance)
        Backend.info(f"Provisioned Twilio subaccount for org: {instance.org_id}")
    except Exception as exc:  # pylint: disable=broad-except
        Backend.error(f"Failed to provision Twilio for org {instance.org_id}: {exc}")

@receiver(post_save, sender=OrgConfig)
def create_default_team_for_org(sender, instance: 'OrgConfig', created, **kwargs):
    """Ensure each org has a default team."""

    if not created:
        return

    try:
        # Create default team for this org if not exists
        Team.objects.get_or_create(
            org_id=instance.org_id,
            is_default=True,
            defaults={
                'name': DEFAULT_TEAM_NAME,
                'description': DEFAULT_TEAM_DESCRIPTION,
            }
        )
        
        Backend.info(f"Ensured default team for new org: {instance.org_id}")
        
    except Exception as exc:  # pylint: disable=broad-except
        # Avoid blocking org creation on team errors
        Backend.error(
            f"Failed to ensure default team for org {instance.org_id}: {exc}"
        )


class WhitelistedIp(models.Model):
    """List of IP addresses allowed to call GigaML APIs for a specific organization"""
    org_config = models.OneToOneField(OrgConfig, on_delete=models.CASCADE, related_name="whitelisted_ips")
    ips = models.JSONField(default=list, help_text="List of IPv4/IPv6 addresses or CIDR blocks that are allowed to call the APIs")
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Whitelisted IPs"
        verbose_name_plural = "Whitelisted IPs"

    def __str__(self):
        status = "enabled" if self.enabled else "disabled"
        return f"{len(self.ips)} IPs ({status}) for {self.org_config.org_id}"


# ---------------------------------------------------------------------------
# Team Models for Stage 1 Implementation
# ---------------------------------------------------------------------------

class Team(models.Model):
    """Represents a logical group within an organization"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_id = models.CharField(max_length=100, db_index=True)  # PropelAuth org ID
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    is_default = models.BooleanField(default=False)
    git_sync_enabled = models.BooleanField(default=False)
    github_repo_name = models.CharField(max_length=100, null=True, blank=True, unique=True)  # GitHub repo name for webhook lookup
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('org_id', 'name')
        indexes = [
            models.Index(fields=["org_id", "is_default"], name="team_org_id_is_default_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['org_id', 'is_default'],
                condition=models.Q(is_default=True),
                name='unique_default_team_per_org'
            )
        ]

    def delete(self, *args, **kwargs):
        """Override delete to prevent deletion of default teams"""
        if self.is_default:
            raise PermissionDenied("Cannot delete default team. Default teams are protected from deletion.")
        return super().delete(*args, **kwargs)

    def save(self, *args, **kwargs):
        """Override save to auto-create default workspace for every team."""
        super().save(*args, **kwargs)

        try:
            from workspace.models import Workspace  # Lazy import to avoid circular dependency

            Workspace.objects.get_or_create_default(self)
        except Exception as exc:
            Backend.error(f"Failed to create default workspace for team {self.id}: {exc}")

    def __str__(self):
        return f"{self.name} ({self.org_id})"


class TeamMembership(models.Model):
    """Maps users to teams with roles for future permission scoping"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='memberships')
    user_id = models.CharField(max_length=100)  # PropelAuth user ID
    user_name = models.CharField(max_length=200, blank=True, null=True)  # Cached from PropelAuth
    user_email = models.EmailField(blank=True, null=True)  # Cached from PropelAuth
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('team', 'user_id')
        indexes = [
            models.Index(fields=["user_id"], name="teammembership_user_id_idx"),
        ]

    def __str__(self):
        return f"{self.user_id} -> {self.team.name}"


@receiver(post_delete, sender=Team)
def ensure_default_team_after_delete(sender, instance: 'Team', using, **kwargs):
    """Ensure an org always has a default team after any team deletion."""
    try:
        # If a default team still exists, nothing to do
        if Team.objects.filter(org_id=instance.org_id, is_default=True).exists():
            return

        # Try to promote any existing team to default
        other_team = Team.objects.filter(org_id=instance.org_id).first()
        if other_team:
            other_team.is_default = True
            other_team.save(update_fields=['is_default'])
            Backend.info(f"Promoted team {other_team.id} to default for org {instance.org_id} after deletion")
            return

        # If no teams remain, create a fresh default team
        Team.objects.create(
            org_id=instance.org_id,
            name=DEFAULT_TEAM_NAME,
            description=DEFAULT_TEAM_DESCRIPTION,
            is_default=True,
        )
        Backend.info(f"Recreated default team for org {instance.org_id} after last team deletion")
    except Exception as exc:
        Backend.error(f"Failed to ensure default team for org {instance.org_id} after deletion: {exc}")