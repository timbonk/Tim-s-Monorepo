"""Importer for shared code resources (executable blocks + post-conversation code)."""

import uuid
from typing import Any, Dict, Optional, Tuple

from django.db import transaction
from django.utils import timezone

from agents.git_sync.constants import GitSyncUser, IDPrefixes, ImportStatus
from agents.git_sync.exceptions import ValidationError
from agents.git_sync.importers.base import ResourceImporter
from agents.models import (
    PublishStatus,
    SharedCodeKind,
    SharedCodeTemplate,
    SharedCodeVersion,
)
from core.models.mixins import VersionedEntityMixin
from logger import Backend
from shared.utils.git_utils import to_git_name


class SharedCodeImporter(ResourceImporter):
    """Import shared code blocks from git sync JSON data.

    Handles create-or-update logic with content-hash-based change detection.
    Each import produces a new committed version only when content has changed.
    """

    def resolve_template(self, git_name: str) -> Optional[SharedCodeTemplate]:
        """Look up an existing shared code template by git_name within the team."""
        return SharedCodeTemplate.objects.resolve_by_git_name(
            git_name=git_name, team_id=self.team_id
        )

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate import data and return extracted fields.

        Raises ValidationError if required fields are missing.
        """
        name = (data.get("name") or "").strip()
        if not name:
            raise ValidationError("Shared code name is required")

        # git_name is the stable identifier for matching across git <-> DB.
        # Old exports may lack it, so fall back to deriving from name.
        # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
        git_name = (data.get("git_name") or "").strip()
        if not git_name:
            git_name = to_git_name(name)

        git_name = self.extract_git_name({**data, "git_name": git_name})

        kind = (data.get("kind") or "").strip()
        if not kind:
            raise ValidationError("Shared code kind is required")
        if kind not in [k.value for k in SharedCodeKind]:
            raise ValidationError(
                f"Invalid kind '{kind}': must be one of {[k.value for k in SharedCodeKind]}"
            )

        return {
            "name": name,
            "git_name": git_name,
            "kind": kind,
            "description": data.get("description", ""),
            "code": data.get("code", ""),
            "input_schema": data.get("input_schema"),
            "commit_message": data.get("commit_message", ""),
        }

    def import_resource(
        self,
        data: Dict[str, Any],
        track_new_ids: Optional[Dict[str, Any]] = None,
    ) -> Tuple[SharedCodeVersion, ImportStatus]:
        """Import a single shared code resource. Returns (version, status)."""
        fields = self.validate(data)
        git_name = fields["git_name"]

        if not self.workspace:
            raise ValidationError(
                f"No default workspace found for team {self.team_id}"
            )

        template = self.resolve_template(git_name)

        if template:
            return self._update_existing(template, fields)
        else:
            return self._create_new(fields, track_new_ids)

    def _create_new(
        self,
        fields: Dict[str, Any],
        track_new_ids: Optional[Dict[str, Any]] = None,
    ) -> Tuple[SharedCodeVersion, ImportStatus]:
        """Create a brand-new template + first committed version + draft."""
        template_id = f"{IDPrefixes.SHARED_CODE}{uuid.uuid4()}"
        name = fields["name"]
        git_name = fields["git_name"]

        Backend.info(
            f"Creating new shared code template: {name} ({git_name}) -> {template_id}"
        )

        with transaction.atomic():
            template = SharedCodeTemplate(
                id=template_id,
                name=name,
                git_name=git_name,
                description=fields["description"],
                kind=fields["kind"],
                org_id=self.org_id,
                team_id=self.team_id,
                is_active=True,
                created_by_id=GitSyncUser.ID,
                created_by_name=GitSyncUser.NAME,
            )
            template.save()

            workspace = self.workspace

            content_hash = VersionedEntityMixin.hash_content({
                "code": fields["code"],
                "input_schema": fields["input_schema"],
            })

            committed = SharedCodeVersion.objects.create(
                template=template,
                workspace=workspace,
                version=1,
                code=fields["code"],
                input_schema=fields["input_schema"],
                commit_message=fields["commit_message"],
                content_hash=content_hash,
                status=PublishStatus.PUBLISHED.value,
                published_at=timezone.now(),
                created_by_id=GitSyncUser.ID,
                created_by_name=GitSyncUser.NAME,
            )

            self._ensure_draft(template, workspace, committed)

        if track_new_ids is not None and "shared_code" in track_new_ids:
            track_new_ids["shared_code"].append({
                "name": name,
                "git_name": git_name,
                "template_id": template_id,
            })
            
        Backend.info(
            f"Created shared code {name} v{committed.version} "
            f"(template: {template.id}, version: {committed.id})"
        )

        return committed, ImportStatus.CREATED

    def _update_existing(
        self,
        template: SharedCodeTemplate,
        fields: Dict[str, Any],
    ) -> Tuple[SharedCodeVersion, ImportStatus]:
        """Update an existing template: sync template fields, publish if content changed."""
        # SECURITY: Verify template belongs to same org AND team
        if str(template.org_id) != str(self.org_id):
            raise ValidationError(
                f"Shared code template {template.id} belongs to org {template.org_id}, "
                f"cannot import into org {self.org_id}."
            )
        if str(template.team_id) != str(self.team_id):
            raise ValidationError(
                f"Shared code template {template.id} belongs to team {template.team_id}, "
                f"cannot import into team {self.team_id}."
            )

        workspace = self.workspace

        # Content-hash-based change detection
        new_hash = VersionedEntityMixin.hash_content({
            "code": fields["code"],
            "input_schema": fields["input_schema"],
        })

        with transaction.atomic():
            # Sync template-level fields regardless of content changes
            update_fields = []
            if template.name != fields["name"]:
                template.name = fields["name"]
                update_fields.append("name")
            if template.description != fields["description"]:
                template.description = fields["description"]
                update_fields.append("description")
            if template.kind != fields["kind"]:
                template.kind = fields["kind"]
                update_fields.append("kind")
            if not template.git_name:
                template.git_name = fields["git_name"]
                update_fields.append("git_name")
            if update_fields:
                update_fields.append("updated_at")
                template.save(update_fields=update_fields)

            current_version = SharedCodeVersion.objects.latest_version(
                template, workspace
            )

            if current_version and current_version.content_hash == new_hash:
                Backend.info(
                    f"No changes detected for shared code '{template.name}', skipping"
                )
                self._ensure_draft(template, workspace, current_version)
                return current_version, ImportStatus.UNCHANGED

            # Content changed — publish new version.
            # If a draft exists, preserve it (user may be editing in UI) and
            # create the committed version directly. Otherwise use the standard
            # draft→publish flow.
            content_fields = {
                "code": fields["code"],
                "input_schema": fields["input_schema"],
                "commit_message": fields["commit_message"],
                "created_by_id": GitSyncUser.ID,
                "created_by_name": GitSyncUser.NAME,
            }

            draft = SharedCodeVersion.objects.get_draft(template, workspace)
            if draft:
                # Draft exists — don't touch it, create committed version directly
                next_version = SharedCodeVersion.objects.get_next_version_number(
                    template, workspace
                )
                committed = SharedCodeVersion.objects.create(
                    template=template,
                    workspace=workspace,
                    version=next_version,
                    content_hash=new_hash,
                    status=PublishStatus.PUBLISHED.value,
                    published_at=timezone.now(),
                    **content_fields,
                )
            else:
                # No draft — use standard draft→publish flow
                SharedCodeVersion.objects.create_draft(
                    template=template,
                    workspace=workspace,
                    status=PublishStatus.DRAFT.value,
                    **content_fields,
                )
                committed = SharedCodeVersion.objects.publish(template, workspace)

            Backend.info(
                f"Updated shared code {template.name} -> v{committed.version} "
                f"(template: {template.id}, version: {committed.id})"
            )

            return committed, ImportStatus.UPDATED

    @staticmethod
    def _ensure_draft(template, workspace, source_version):
        """Ensure a draft row exists for the template, seeded from source_version.

        If a draft already exists it is left untouched to preserve in-progress edits.
        """
        if SharedCodeVersion.objects.get_draft(template, workspace):
            return

        SharedCodeVersion.objects.create_draft(
            template=template,
            workspace=workspace,
            code=source_version.code,
            input_schema=source_version.input_schema,
            commit_message=source_version.commit_message,
            status=PublishStatus.DRAFT.value,
            created_by_id=GitSyncUser.ID,
            created_by_name=GitSyncUser.NAME,
        )
