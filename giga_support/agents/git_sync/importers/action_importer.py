from typing import Any, Dict, Optional, Tuple

from django.db import transaction

from actions.models import LLMActionVersion, LLMActionTemplate, default_input_schema
from agents.git_sync.constants import GitSyncUser, ImportStatus
from agents.git_sync.exceptions import ValidationError
from agents.git_sync.importers.base import ResourceImporter
from logger import Backend
from shared.utils.git_utils import to_git_name


class ActionImporter(ResourceImporter):
    """Import actions using template/version model.

    Actions are identified by git_name (kebab-case, derived from the Python
    identifier name). Creates/updates template -> draft -> publish flow.
    """

    def resolve_template(self, git_name: str) -> Optional[LLMActionTemplate]:
        """Resolve an action template by git_name within the team."""
        if not git_name:
            return None
        return LLMActionTemplate.objects.resolve_by_git_name(
            git_name, self.team_id
        )

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and extract action fields with defaults from import data."""
        name = data.get("name") or ""
        if not name:
            raise ValidationError("Action name is required")

        # git_name is the stable identifier for matching across git ↔ DB.
        # Old exports may lack it, so fall back to deriving from name.
        # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
        git_name = (data.get("git_name") or "").strip()
        if not git_name:
            git_name = to_git_name(name)

        input_schema = data.get("input_schema") or default_input_schema()
        if not isinstance(input_schema, dict) or input_schema.get("type") != "object":
            raise ValidationError("input_schema.type must be 'object'")
        if "properties" in input_schema and not isinstance(input_schema.get("properties"), dict):
            raise ValidationError("input_schema.properties must be an object")

        return {
            "name": name,
            "git_name": git_name,
            "description": data.get("description") or "",
            "method": data.get("method") or "GET",
            "url": data.get("url") or "",
            "headers": data.get("headers") or [],
            "input_schema": input_schema,
        }

    def _create_new(
        self, fields: Dict[str, Any], track_new_ids: Optional[Dict[str, Any]]
    ) -> Tuple[LLMActionVersion, ImportStatus]:
        """Create a new action: template -> draft -> publish."""
        action_name = fields["name"]
        git_name = fields["git_name"]
        Backend.info(f"Creating new action template: {action_name} ({git_name})")

        with transaction.atomic():
            template = LLMActionTemplate.objects.create(
                org_id=self.org_id,
                team_id=self.team_id,
                name=action_name,
                git_name=git_name,
                description=fields["description"],
                user_id=GitSyncUser.ID,
            )

            draft_fields = {
                'method': fields["method"],
                'url': fields["url"],
                'headers': fields["headers"],
                'input_schema': fields["input_schema"],
                'tested_fields': [],
                'tested': True,  # Git-imported actions are considered tested
                # Deprecated fields for backward compat
                'name': action_name,
                'description': fields["description"],
                'org_id': self.org_id,
                'user_id': GitSyncUser.ID,
                'status': 'DRAFT',
                'team_id': self.team_id,
            }
            LLMActionVersion.objects.create_draft(template=template, workspace=self.workspace, **draft_fields)
            ver = LLMActionVersion.objects.publish(template, self.workspace)

        if track_new_ids is not None and "actions" in track_new_ids:
            track_new_ids["actions"].append({"name": action_name, "git_name": git_name, "id": ver.id})

        Backend.info(f"Created action {action_name} v{ver.version} (template: {template.id})")
        return ver, ImportStatus.CREATED

    def _update_existing(
        self, template: LLMActionTemplate, fields: Dict[str, Any]
    ) -> Tuple[LLMActionVersion, ImportStatus]:
        """Compare content hash and update an existing action if changed."""
        from core.models import VersionedEntityMixin

        action_name = fields["name"]
        git_name = fields["git_name"]
        description = fields["description"]

        latest = template.versions.filter(
            version__isnull=False, workspace=self.workspace
        ).order_by('-version').first()

        content_for_hash = {
            'method': fields["method"],
            'url': fields["url"],
            'headers': fields["headers"],
            'input_schema': fields["input_schema"],
        }
        new_hash = VersionedEntityMixin.hash_content(content_for_hash)

        with transaction.atomic():
            # Sync template-level fields regardless of content changes
            update_fields = []
            if template.name != action_name:
                template.name = action_name
                update_fields.append('name')
            if template.description != description:
                template.description = description
                update_fields.append('description')
            if not template.git_name:
                template.git_name = git_name
                update_fields.append('git_name')
            if update_fields:
                update_fields.append('updated_at')
                template.save(update_fields=update_fields)

            if latest and latest.content_hash == new_hash:
                Backend.info(f"No content changes for action '{action_name}', skipping update")
                return latest, ImportStatus.UNCHANGED

            # Content changed: update or create draft, then publish
            draft = LLMActionVersion.objects.get_draft(template, self.workspace)
            content_fields = {
                'method': fields["method"],
                'url': fields["url"],
                'headers': fields["headers"],
                'input_schema': fields["input_schema"],
                'tested': True,  # Git-imported actions are considered tested
                # Deprecated fields for backward compat
                'name': action_name,
                'description': description,
            }
            if draft:
                LLMActionVersion.objects.update_draft(template, self.workspace, **content_fields)
            else:
                full_fields = {
                    **content_fields,
                    'tested_fields': [],
                    'org_id': self.org_id,
                    'user_id': GitSyncUser.ID,
                    'status': 'DRAFT',
                    'team_id': self.team_id,
                }
                LLMActionVersion.objects.create_draft(template=template, workspace=self.workspace, **full_fields)

            ver = LLMActionVersion.objects.publish(template, self.workspace)

        Backend.info(f"Updated action {action_name} v{ver.version} (template: {template.id})")
        return ver, ImportStatus.UPDATED

    def import_resource(
        self, data: Dict[str, Any], track_new_ids: Optional[Dict[str, Any]] = None
    ) -> Tuple[LLMActionVersion, ImportStatus]:
        """Import action from structured JSON data."""
        fields = self.validate(data)

        template = self.resolve_template(fields["git_name"])

        if not self.workspace:
            Backend.warning(f"No default workspace for team {self.team_id}, cannot import action '{fields['name']}'")
            raise ValidationError(f"No default workspace for team {self.team_id}")

        if not template:
            return self._create_new(fields, track_new_ids)

        return self._update_existing(template, fields)
