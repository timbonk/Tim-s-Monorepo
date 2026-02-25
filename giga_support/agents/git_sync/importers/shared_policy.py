import uuid
from typing import Any, Dict, Optional, Tuple
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from agents.git_sync.constants import GitSyncUser, ImportStatus, configs_equal
from agents.git_sync.exceptions import ValidationError
from agents.git_sync.importers.base import ResourceImporter
from agents.models import SharedPolicyTemplate, SharedPolicyVersion
from logger import Backend


class SharedPolicyImporter(ResourceImporter):
    """Imports shared policies from git sync JSON data."""

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and validate required fields from policy data."""
        git_name = self.extract_git_name(data)
        policy_name = data.get("name", "")

        if not self.workspace:
            raise ValidationError(
                f"No default workspace found for team {self.team_id}. "
                f"Cannot import shared policy."
            )

        return {
            "git_name": git_name,
            "policy_name": policy_name,
        }

    def resolve_template(self, git_name: str) -> Optional[SharedPolicyTemplate]:
        """Look up existing template by git_name within the org and team."""
        return SharedPolicyTemplate.objects.filter(
            git_name=git_name, org_id=self.org_id, team_id=self.team_id
        ).first()

    def import_resource(
        self, data: Dict[str, Any], track_new_ids: Optional[Dict[str, Any]] = None
    ) -> Tuple[SharedPolicyVersion, ImportStatus]:
        """Import a shared policy, creating or updating template and version."""
        fields = self.validate(data)
        git_name = fields["git_name"]
        policy_name = fields["policy_name"]
        template_id = self._resolve_or_create_id(git_name, policy_name, track_new_ids)

        Backend.info(f"Importing shared policy: {policy_name} ({git_name})")

        with transaction.atomic():
            template = self._upsert_template(UUID(template_id), data, git_name)

            unchanged = self._check_unchanged(template, data)
            if unchanged is not None:
                return unchanged

            return self._create_version(template, data)

    def _resolve_or_create_id(
        self,
        git_name: str,
        policy_name: str,
        track_new_ids: Optional[Dict[str, Any]],
    ) -> str:
        """Resolve existing template ID or generate a new one."""
        existing = self.resolve_template(git_name)
        if existing:
            Backend.info(f"Found existing shared policy by git_name: {git_name} -> {existing.id}")
            return str(existing.id)

        template_id = str(uuid.uuid4())
        Backend.info(
            f"Generated new template_id for shared policy: "
            f"{policy_name} ({git_name}) -> {template_id}"
        )
        if track_new_ids is not None and "shared_policies" in track_new_ids:
            track_new_ids["shared_policies"].append({
                "name": policy_name,
                "git_name": git_name,
                "template_id": template_id,
            })
        return template_id

    def _upsert_template(
        self, template_uuid: UUID, data: Dict[str, Any], git_name: str
    ) -> SharedPolicyTemplate:
        """Create or update the template record."""
        template, created = SharedPolicyTemplate.objects.get_or_create(
            id=template_uuid,
            defaults={
                "name": data["name"],
                "git_name": git_name,
                "description": data.get("description", ""),
                "policy_type": data["policy_type"],
                "org_id": self.org_id,
                "team_id": self.team_id,
                "created_by_id": GitSyncUser.ID,
            },
        )

        if created:
            return template

        # SECURITY: Verify template belongs to same org AND team
        if str(template.org_id) != str(self.org_id):
            raise ValidationError(
                f"Shared policy template {template_uuid} belongs to org "
                f"{template.org_id}, cannot import into org {self.org_id}. "
                f"Template IDs must be globally unique."
            )
        if str(template.team_id) != str(self.team_id):
            raise ValidationError(
                f"Shared policy template {template_uuid} belongs to team "
                f"{template.team_id}, cannot import into team {self.team_id}. "
                f"Template IDs must be unique per team."
            )

        template.name = data["name"]
        if not template.git_name:
            template.git_name = git_name
        template.description = data.get("description", "")
        template.policy_type = data["policy_type"]
        template.save()
        return template

    def _check_unchanged(
        self, template: SharedPolicyTemplate, data: Dict[str, Any]
    ) -> Optional[Tuple[SharedPolicyVersion, ImportStatus]]:
        """Return (version, UNCHANGED) if current version matches import data, else None."""
        current_version = SharedPolicyVersion.objects.latest_version(
            template, self.workspace
        )
        if not current_version:
            return None

        # Normalize blocks_snapshot: strip "name" field (metadata only)
        current_blocks = (
            current_version.blocks_snapshot.copy()
            if current_version.blocks_snapshot
            else {}
        )
        import_blocks = (
            data.get("blocks_snapshot", {}).copy()
            if data.get("blocks_snapshot")
            else {}
        )
        current_blocks.pop("name", None)
        import_blocks.pop("name", None)

        current_data = {
            "policy_type": template.policy_type,
            "name": template.name,
            "description": template.description or "",
            "blocks_snapshot": current_blocks,
            "runtime_condition_expr": current_version.runtime_condition_expr or "",
        }
        import_data_normalized = {
            "policy_type": data["policy_type"],
            "name": data["name"],
            "description": data.get("description", ""),
            "blocks_snapshot": import_blocks,
            "runtime_condition_expr": data.get("runtime_condition_expr") or "",
        }

        if configs_equal(current_data, import_data_normalized):
            Backend.info(f"No changes detected for shared policy '{template.name}', skipping")
            return current_version, ImportStatus.UNCHANGED

        return None

    def _create_version(
        self, template: SharedPolicyTemplate, data: Dict[str, Any]
    ) -> Tuple[SharedPolicyVersion, ImportStatus]:
        """Create a new policy version."""
        new_version = SharedPolicyVersion.objects.get_next_version_number(
            template, self.workspace
        )

        # Ensure blocks_snapshot has name field for BlockNote validation
        blocks_snapshot = (
            data.get("blocks_snapshot", {}).copy()
            if data.get("blocks_snapshot")
            else {}
        )
        if "name" not in blocks_snapshot:
            blocks_snapshot["name"] = template.name

        runtime_condition_expr = (data.get("runtime_condition_expr") or "").strip()
        hashable_content = {
            "blocks_snapshot": blocks_snapshot,
            "runtime_condition_expr": runtime_condition_expr,
        }
        content_hash = (
            SharedPolicyVersion.hash_content(hashable_content)
            if (blocks_snapshot or runtime_condition_expr)
            else ""
        )

        policy_version = SharedPolicyVersion.objects.create(
            template=template,
            version=new_version,
            blocks_snapshot=blocks_snapshot,
            runtime_condition_expr=runtime_condition_expr,
            workspace=self.workspace,
            content_hash=content_hash,
            published_at=timezone.now(),
        )

        Backend.info(
            f"Imported shared policy {template.name} "
            f"v{policy_version.version} (template: {template.id})"
        )
        return policy_version, ImportStatus.CREATED
