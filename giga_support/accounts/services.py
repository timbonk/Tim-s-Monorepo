import traceback
import uuid
from typing import List, Optional

from analytics.models import TicketsTableView
from analytics.services.tickets_table_service import (
    create_default_ticket_table_views,
    create_voice_specific_views,
)
from django.db import transaction
from logger import Backend
from services.types import OrgConfigsFilter, TicketMedium

from agents.internal.atlas.main import create_or_get_atlas_template

from shared.utils.pydantic_model_generator import generate_pydantic_model

from .constants import DEFAULT_TEAM_DESCRIPTION, DEFAULT_TEAM_NAME
from .models import Memory, MemoryConfig, OrgConfig, Team, TeamMembership
from .types import TeamMember


class AccountService:
    @staticmethod
    def get_all_configs(org_id: str) -> dict:
        """
        Retrieve organization configuration for a given org_id.
        Create a new one based on the default if it doesn't exist.
        """
        try:
            Backend.info(f"Retrieving configuration for org_id: {org_id}")

            # Check if config exists for this org_id
            config = OrgConfig.objects.filter(org_id=org_id).first()
            
            # If no config found, create one based on the default config
            if not config:
                Backend.info(f"No configuration found for org_id: {org_id}. Creating new config based on default.")
                default_config = OrgConfig.get_default_config()

                # Create a new config with default mediums (voice, chat)
                config = OrgConfig.objects.create(
                    org_id=org_id,
                    config_data=default_config.config_data
                )
                Backend.info(f"Created new configuration for org_id: {org_id}")
            
            # Get a copy of the config data to work with
            config_data = config.config_data.copy() if config.config_data else {}
            updated = False
            
            # Get default config to use as a reference
            default_config = OrgConfig.get_default_config()
            default_data = default_config.config_data
            
            # Handle ticket_mediums - ensure all default mediums are present
            default_mediums = default_data.get('ticket_mediums', [
                TicketMedium.VOICE.value
            ])
            
            # If missing entirely, add all default mediums
            if 'ticket_mediums' not in config_data:
                config_data['ticket_mediums'] = default_mediums.copy()
                updated = True

            # Create default ticket table views if they don't exist
            existing_views = TicketsTableView.objects.filter(org_id=org_id)
            existing_mediums = {view.ticket_medium for view in existing_views}
            
            # Create missing views for each ticket medium
            for medium in config_data['ticket_mediums']:
                if medium not in existing_mediums:
                    create_default_ticket_table_views(org_id=org_id, ticket_medium=medium)
                    updated = True
                    Backend.info(f"Created default ticket table view for {medium} for org_id: {org_id}")
                elif medium == TicketMedium.VOICE.value:
                    # For voice tickets, check if we have all the required views
                    existing_voice_views = existing_views.filter(ticket_medium=medium)
                    existing_view_names = {view.name for view in existing_voice_views}
                    required_views = {"Operations", "Needs Review", "Happy Paths"}
                    
                    if not required_views.issubset(existing_view_names):
                        # Create missing voice-specific views
                        create_voice_specific_views(org_id)
                        Backend.info(f"Created missing voice-specific views for org_id: {org_id}")
                        updated = True

            # Check if is_beta field exists, add it if missing
            if 'is_beta' not in config_data:
                config_data['is_beta'] = False
                updated = True
                Backend.info(f"Added missing is_beta field (default: False) to org_id: {org_id}")

            if 'is_amazon_connect' not in config_data:
                config_data['is_amazon_connect'] = False
                updated = True
                Backend.info(f"Added missing is_amazon_connect field (default: False) to org_id: {org_id}")

            # Check if is_insights_enabled field exists, add it if missing
            if 'is_insights_enabled' not in config_data:
                config_data['is_insights_enabled'] = False
                updated = True
                Backend.info(f"Added missing is_insights_enabled field (default: False) to org_id: {org_id}")
            
            # Feature flag: enable Policies markdown export (SOP download)
            if 'is_policies_markdown_export_enabled' not in config_data:
                config_data['is_policies_markdown_export_enabled'] = False
                updated = True
                Backend.info(
                    f"Added missing is_policies_markdown_export_enabled field (default: False) to org_id: {org_id}"
                )

            # Save the updated config only if we made changes
            if updated:
                config.config_data = config_data
                config.save()
                Backend.info(f"Updated configuration for org_id: {org_id} with missing default fields")
            
            # Ensure internal Atlas template exists; provision if missing
            try:
                if not config_data.get('atlas_template_id'):
                    with transaction.atomic():
                        # Re-check with a lock to prevent concurrent provisioning
                        locked_config = OrgConfig.objects.select_for_update().get(org_id=org_id)
                        locked_data = locked_config.config_data or {}
                        
                        if not locked_data.get('atlas_template_id'):
                            tpl_id = create_or_get_atlas_template(org_id)
                            if tpl_id:
                                # Reload latest config_data snapshot (provisioner persisted the ID)
                                config.refresh_from_db()
                                config_data = config.config_data.copy() if config.config_data else config_data
                                config_data['atlas_template_id'] = tpl_id
                                Backend.info(f"Provisioned internal Atlas template for org_id: {org_id}")
                        else:
                            # Another request already provisioned it
                            config_data['atlas_template_id'] = locked_data['atlas_template_id']
            except Exception as e:
                Backend.error(f"Failed to provision internal Atlas template for org {org_id}: {str(e)}")

            # SECURITY FIX: Remove secrets before returning to client
            config_data.pop('atlas_secret', None)
            
            # Return the config data
            return config_data
        
        except Exception as e:
            Backend.error(f"Error retrieving configuration for org_id {org_id}: {str(e)}, traceback: {traceback.format_exc()}")
            raise

    @staticmethod
    def get_all_org_configs(filter_params: Optional[dict] = None) -> List[dict]:
        """
        Retrieve organization configurations for all orgs with optional filtering.
        
        Args:
            filter_params: Optional dictionary of filter parameters to filter org configs by
            
        Returns:
            List of organization configurations matching the filter criteria
        """
        try:
            # Start with all configs
            configs = OrgConfig.objects.all()
            
            if filter_params:
                # Convert dictionary to OrgConfigsFilter object
                filter_obj = OrgConfigsFilter(**filter_params)
                
                # Convert configs to list for filtering
                configs_list = list(configs)
                filtered_configs = []
                
                for config in configs_list:
                    config_data = config.config_data
                    matches_filter = True
                    
                    # Check each filter parameter if it exists
                    if filter_obj.is_insights_enabled is not None:
                        if config_data.get('is_insights_enabled') != filter_obj.is_insights_enabled:
                            matches_filter = False
                            
                    if filter_obj.is_beta is not None:
                        if config_data.get('is_beta') != filter_obj.is_beta:
                            matches_filter = False
                        
                    if filter_obj.is_amazon_connect is not None:
                        if config_data.get('is_amazon_connect') != filter_obj.is_amazon_connect:
                            matches_filter = False
                            
                    if filter_obj.ticket_mediums is not None:
                        # Check if any of the specified mediums are in the org's mediums
                        org_mediums = set(config_data.get('ticket_mediums', []))
                        filter_mediums = set(filter_obj.ticket_mediums)
                        if not org_mediums.intersection(filter_mediums):
                            matches_filter = False
                    
                    # Check WhatsApp enabled (has whatsapp_session_window_hours in twilio_config)
                    twilio_config = config.twilio_config or {}
                    has_whatsapp = twilio_config.get('whatsapp_session_window_hours') is not None
                    if filter_obj.is_whatsapp_enabled is not None:
                        if has_whatsapp != filter_obj.is_whatsapp_enabled:
                            matches_filter = False
                            
                    if matches_filter:
                        # SECURITY FIX: Remove secrets before returning to client
                        config_data = config_data.copy() if config_data else {}
                        config_data.pop('atlas_secret', None)
                        result_item = {
                            'org_id': config.org_id,
                            'config_data': config_data
                        }
                        # Include whatsapp_session_window_hours if org has WhatsApp
                        if has_whatsapp:
                            result_item['whatsapp_session_window_hours'] = twilio_config.get('whatsapp_session_window_hours')
                        filtered_configs.append(result_item)
                
                return filtered_configs
            
            # If no filters, return all configs
            result = []
            for config in configs:
                config_data = config.config_data.copy() if config.config_data else {}
                config_data.pop('atlas_secret', None)
                result.append({
                    'org_id': config.org_id,
                    'config_data': config_data
                })
            return result
        
        except Exception as e:
            Backend.error(f"Error retrieving org configurations: {str(e)}, traceback: {traceback.format_exc()}")
            raise


# ---------------------------------------------------------------------------
# Team Service for Stage 1 Implementation
# ---------------------------------------------------------------------------

class TeamService:
    @staticmethod
    def create_default_team_for_org(org_id: str):
        """Create a default team for an organization"""
        try:
            team, created = Team.objects.get_or_create(
                org_id=org_id,
                is_default=True,
                defaults={
                    'name': DEFAULT_TEAM_NAME,
                    'description': DEFAULT_TEAM_DESCRIPTION
                }
            )
            Backend.info(f"Default team {'created' if created else 'already exists'} for org_id: {org_id}")
            return team
        except Exception as e:
            Backend.error(f"Error creating default team for org_id {org_id}: {str(e)}, traceback: {traceback.format_exc()}")
            raise
    
    @staticmethod
    def get_user_teams(user_id: str, org_id: str):
        """Get all teams a user belongs to in an organization"""
        try:
            return Team.objects.filter(
                org_id=org_id,
                memberships__user_id=user_id
            ).distinct()
        except Exception as e:
            Backend.error(f"Error getting teams for user {user_id} in org {org_id}: {str(e)}")
            return Team.objects.none()
    
    @staticmethod
    def get_default_team(org_id: str):
        """Get the default team for an organization"""
        try:
            return Team.objects.filter(org_id=org_id, is_default=True).first()
        except Exception as e:
            Backend.error(f"Error getting default team for org {org_id}: {str(e)}")
            return None
    
    @staticmethod
    def get_user_active_team(user_id: str, org_id: str, client_team_id: str = None):
        """
        Get user's active team with localStorage approach
        
        Priority:
        1. client_team_id (from frontend localStorage)
        2. Default team (fallback)
        
        Note: User team membership is now ensured during authentication,
        so we don't need to check it here.
        """
        try:
            # Check client-provided team ID first
            if client_team_id:
                try:
                    team = Team.objects.get(id=client_team_id, org_id=org_id)
                    # Validate user belongs to this team
                    if TeamMembership.objects.filter(team=team, user_id=user_id).exists():
                        return team
                except Team.DoesNotExist:
                    pass
            
            # Fallback to default team
            return TeamService.get_default_team(org_id)
        except Exception as e:
            Backend.error(f"Error getting active team for user {user_id} in org {org_id}: {str(e)}")
            return TeamService.get_default_team(org_id)
    

    
    @staticmethod
    def get_team_members(team_id: str) -> list[dict]:
        """Get all members of a team"""
        try:
            memberships = TeamMembership.objects.filter(team_id=team_id).select_related('team')
            members = []
            for membership in memberships:
                member = TeamMember(
                    user_id=membership.user_id,
                    user_name=membership.user_name,
                    user_email=membership.user_email,
                    created_at=membership.created_at.isoformat(),
                    team_name=membership.team.name,
                    team_id=str(membership.team.id)
                )
                members.append(member.model_dump())
            return members
        except Exception as e:
            Backend.error(f"Error getting members for team {team_id}: {str(e)}")
            return []

    # ------------------------------------------------------------------
    # Mutating operations for teams and memberships
    # ------------------------------------------------------------------
    @staticmethod
    def create_team(org_id: str, name: str, description: str | None = None) -> Team:
        """Create a new team within an organization."""
        try:
            team = Team.objects.create(
                org_id=org_id,
                name=name.strip(),
                description=(description or "").strip() or None,
                is_default=False,
            )
            return team
        except Exception as e:
            Backend.error(f"Failed to create team in org {org_id}: {e}")
            raise

    @staticmethod
    def delete_team(org_id: str, team_id: str) -> None:
        """Delete a non-default team within an organization."""
        try:
            team = Team.objects.filter(id=team_id, org_id=org_id).first()
            if not team:
                raise ValueError("Team not found")
            team.delete()
        except Exception as e:
            Backend.error(f"Failed to delete team {team_id} in org {org_id}: {e}")
            raise

    @staticmethod
    def add_member(team_id: str, user_id: str, user_name: str | None = None, user_email: str | None = None) -> TeamMembership:
        """Add a user to a team. user_name/email are optional; they will be backfilled on user login."""
        try:
            membership, _ = TeamMembership.objects.get_or_create(
                team_id=team_id,
                user_id=user_id,
                defaults={
                    'user_name': user_name,
                    'user_email': user_email,
                }
            )
            return membership
        except Exception as e:
            Backend.error(f"Failed to add member {user_id} to team {team_id}: {e}")
            raise

    @staticmethod
    def remove_member(team_id: str, user_id: str) -> int:
        """Remove a user from a team. Returns count removed."""
        try:
            deleted, _ = TeamMembership.objects.filter(team_id=team_id, user_id=user_id).delete()
            return deleted
        except Exception as e:
            Backend.error(f"Failed to remove member {user_id} from team {team_id}: {e}")
            raise


# ---------------------------------------------------------------------------
# Memory Service
# ---------------------------------------------------------------------------

class MemoryService:
    """Service for managing memory configurations and memories."""

    @staticmethod
    def duplicate_memory_config(
        org_id: str,
        source_agent_id: str,
        target_agent_id: str,
        target_agent_template_id: str | None = None,
    ) -> MemoryConfig | None:
        """
        Duplicate memory config from a source agent to a target agent.
        
        Args:
            org_id: Organization ID
            source_agent_id: ID of the agent to copy memory config from
            target_agent_id: ID of the agent to copy memory config to
            target_agent_template_id: Optional template ID for the target.
                                      If None, uses the source's agent_template_id.
        
        Returns:
            The newly created MemoryConfig, or None if source has no config.
        """
        try:
            source_config = MemoryConfig.objects.filter(
                org_id=org_id,
                agent_id=source_agent_id,
            ).first()

            if not source_config:
                Backend.info(f"No memory config found for source agent {source_agent_id}")
                return None

            # Use source's template_id if not explicitly provided
            template_id = target_agent_template_id or source_config.agent_template_id

            new_config = MemoryConfig.objects.create(
                org_id=org_id,
                agent_id=target_agent_id,
                agent_template_id=template_id,
                memory_config=source_config.memory_config,
                enabled=source_config.enabled,
            )

            Backend.info(f"Duplicated memory config from agent {source_agent_id} to {target_agent_id}")
            return new_config

        except Exception as e:
            Backend.error(f"Error duplicating memory config: {str(e)}")
            return None

    # -------------------------------------------------------------------------
    # Memory fetching methods
    # -------------------------------------------------------------------------

    @staticmethod
    def get_agent_memory_config(org_id: str, agent_id: str) -> MemoryConfig | None:
        """Get agent-specific memory config (regardless of enabled status)."""
        return MemoryConfig.objects.filter(
            org_id=org_id,
            agent_id=agent_id,
        ).first()

    @staticmethod
    def get_or_create_memory(
        end_user_id: str,
        memory_config: MemoryConfig,
    ) -> tuple[Memory, bool]:
        """Get or create memory for an end user and config."""
        return Memory.objects.get_or_create(
            end_user_id=end_user_id,
            memory_config=memory_config,
            defaults={'memory_data': {}}
        )

    @staticmethod
    def find_org_level_memory(org_id: str, end_user_id: str) -> Memory | None:
        """Find existing org-level memory for an end user."""
        return Memory.objects.filter(
            end_user_id=end_user_id,
            memory_config__org_id=org_id,
            memory_config__agent_id=None
        ).first()

    @staticmethod
    def migrate_memory_data(
        source_memory: Memory,
        target_memory: Memory,
        target_config: MemoryConfig,
        end_user_id: str,
        agent_id: str | None = None,
    ) -> bool:
        """
        Migrate memory data from source to target, validating against target schema.
        
        Returns:
            True if migration succeeded, False if validation failed.
        """
        try:
            # Generate schema from target config
            TargetMemorySchema = generate_pydantic_model(
                target_config.memory_config,
                "TargetMemorySchema"
            )
            
            # Validate source data against target schema
            source_data = source_memory.memory_data or {}
            validated_data = TargetMemorySchema(**source_data)
            
            # Migration successful
            target_memory.memory_data = validated_data.model_dump(mode="json")
            target_memory.save()
            Backend.info(
                f"Migrated memory data for end_user_id: {end_user_id}, agent_id: {agent_id}"
            )
            return True
            
        except Exception as e:
            Backend.warning(
                f"Failed to migrate memory data for end_user_id: {end_user_id}, "
                f"agent_id: {agent_id}. Error: {str(e)}. Using empty memory_data."
            )
            target_memory.memory_data = {}
            target_memory.save()
            return False

    @staticmethod
    def fetch_memory(
        end_user_id: str,
        org_id: str,
        agent_id: str | None = None,
    ) -> Memory | None:
        """
        Fetch memory for an end user, handling agent-specific and org-level configs.
        
        Resolution order:
        1. If agent_id is provided and agent-specific config exists:
           - If enabled: return agent memory (with migration from template/org if new)
           - If disabled: return None (no fallback to org-level)
        2. Otherwise: fall back to org-level memory
        
        Args:
            end_user_id: The end user identifier
            org_id: Organization ID
            agent_id: Optional agent ID for agent-specific config
            
        Returns:
            Memory object or None if memory is disabled
        """
        # Check for agent-specific config (exists regardless of enabled status)
        agent_memory_config = None
        if agent_id:
            agent_memory_config = MemoryService.get_agent_memory_config(org_id, agent_id)

        if agent_memory_config:
            # Agent config exists - check if enabled
            if not agent_memory_config.enabled:
                # Agent memory explicitly disabled - return None, no fallback
                Backend.info(
                    f"Agent memory config disabled for agent_id: {agent_id}, "
                    f"org_id: {org_id}. Returning None."
                )
                return None
            
            return MemoryService._fetch_agent_memory(
                end_user_id=end_user_id,
                org_id=org_id,
                agent_id=agent_id,
                agent_config=agent_memory_config,
            )
        else:
            # No agent-specific config - fall back to org-level
            return MemoryService._fetch_org_memory(
                end_user_id=end_user_id,
                org_id=org_id,
            )

    @staticmethod
    def _fetch_agent_memory(
        end_user_id: str,
        org_id: str,
        agent_id: str,
        agent_config: MemoryConfig,
    ) -> Memory:
        """Handle agent-specific memory fetching with migration logic."""
        
        # Get or create memory
        memory, created = MemoryService.get_or_create_memory(end_user_id, agent_config)
        Backend.info(f"Agent-specific memory {'created' if created else 'retrieved'}: {memory.id}")

        # If memory exists, return it
        if not created:
            return memory

        # Find latest memory associated to the memory config agent template, or org-level memory
        source_memory = MemoryService._find_memory(
            org_id=org_id,
            end_user_id=end_user_id,
            agent_template_id=agent_config.agent_template_id,
        )

        if source_memory and source_memory.memory_data:
            MemoryService.migrate_memory_data(
                source_memory=source_memory,
                target_memory=memory,
                target_config=agent_config,
                end_user_id=end_user_id,
                agent_id=agent_id,
            )
        else:
            Backend.info(
                f"Created empty agent-specific memory for end_user_id: {end_user_id}, "
                f"org_id: {org_id}, agent_id: {agent_id}"
            )

        return memory

    @staticmethod
    def _find_memory(
        org_id: str,
        end_user_id: str,
        agent_template_id: str | None,
    ) -> Memory | None:
        """
        Find the best source memory for migration.
        
        Priority:
        1. Latest memory from same agent_template (with non-empty data)
        2. Org-level memory (fallback)
        """
        # Try latest template-level memory first (exclude empty memory_data)
        if agent_template_id:
            template_memory = Memory.objects.filter(
                end_user_id=end_user_id,
                memory_config__org_id=org_id,
                memory_config__agent_template_id=agent_template_id,
            ).exclude(
                memory_data={}
            ).order_by("-updated_at").first()

            if template_memory:
                return template_memory

        # Fall back to org-level memory
        return MemoryService.find_org_level_memory(org_id, end_user_id)

    @staticmethod
    def _fetch_org_memory(end_user_id: str, org_id: str) -> Memory | None:
        """Handle org-level memory fetching."""
        # First try to find existing org-level memory
        memory = MemoryService.find_org_level_memory(org_id, end_user_id)
        
        if memory:
            # Check if the memory's config is enabled
            if not memory.memory_config.enabled:
                return None
            return memory
        
        # No existing memory - get or create org-level config
        memory_config, created = MemoryConfig.objects.get_or_create(
            org_id=org_id,
            agent_id=None
        )

        if created:
            Backend.info(f"Created default org-level memory config for org_id: {org_id}")
        
        if not memory_config.enabled:
            return None
        
        # Get or create memory
        memory, created = MemoryService.get_or_create_memory(end_user_id, memory_config)
        
        if created:
            Backend.info(f"Created empty memory for end_user_id: {end_user_id}, org_id: {org_id}")
        
        return memory

