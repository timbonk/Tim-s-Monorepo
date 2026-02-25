"""
Base mixins for versioned, workspace-scoped entities.

Provides:
- TemplateMixin / TemplateManager: Base for all template models.
- VersionedEntityManager / VersionedEntityMixin: Draft/committed versioning.

Key concepts:
- version=NULL: Draft/working copy (one per template + workspace)
- version!=NULL: Committed version (immutable)
"""

import hashlib
import json
from typing import Any

from django.db import models

from agents.git_validators import GIT_NAME_VALIDATOR
from shared.utils.git_utils import to_git_name


class TemplateManager(models.Manager):
    """Manager with common query patterns for template models."""

    def resolve_by_git_name(self, git_name, team_id):
        """Look up a template by git_name within a team."""
        return self.filter(git_name=git_name, team_id=team_id).first()


class TemplateMixin(models.Model):
    """Abstract base for all template models.

    Provides:
    - git_name: Auto-generated kebab-case identifier for git sync.

    Subclasses must have a ``name`` field.

    DB constraints (UniqueConstraint on team+git_name, CheckConstraint for
    lowercase) must be declared on each concrete model since constraint names
    must be globally unique.
    """

    git_name = models.CharField(max_length=255, validators=[GIT_NAME_VALIDATOR])

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.git_name:
            self.git_name = to_git_name(self.name)
        self.full_clean()
        super().save(*args, **kwargs)


class VersionedEntityManager(models.Manager):
    """Manager with common query patterns for versioned entities."""

    def drafts(self):
        """Return all drafts (records with version=NULL)."""
        return self.filter(version__isnull=True)

    def committed(self):
        """Return all committed versions (records with version!=NULL)."""
        return self.filter(version__isnull=False)

    def in_workspace(self, workspace):
        """Return drafts in the given workspace."""
        return self.filter(workspace=workspace, version__isnull=True)

    def versions_for_template(self, template, workspace):
        """
        Return all committed versions for a template in a workspace,
        ordered by version descending.

        Models using this manager must define a TEMPLATE_FK_NAME class attribute
        specifying the name of the ForeignKey field pointing to the template.
        """
        return self.filter(
            **{self.model.TEMPLATE_FK_NAME: template},
            workspace=workspace,
            version__isnull=False,
        ).order_by("-version")

    def latest_version(self, template, workspace):
        """Return the most recent committed version for a template in a workspace, or None."""
        return self.versions_for_template(template, workspace).first()

    def get_next_version_number(self, template, workspace) -> int:
        """Return the next available version number for a template in a workspace."""
        latest = self.versions_for_template(template, workspace).first()
        return (latest.version if latest else 0) + 1

    def get_draft(self, template, workspace):
        """Get the draft (version=NULL) for a template in a workspace."""
        return self.filter(
            **{self.model.TEMPLATE_FK_NAME: template},
            workspace=workspace,
            version__isnull=True,
        ).first()

    def create_draft(self, template, workspace, **fields):
        """
        Create a new draft for a template in a workspace.
        Raises IntegrityError if a draft already exists (enforced by DB constraint).
        """
        draft = self.model(
            **{self.model.TEMPLATE_FK_NAME: template},
            workspace=workspace,
            version=None,
            **fields,
        )
        draft.content_hash = draft.compute_content_hash()
        draft.save()
        return draft

    def update_draft(self, template, workspace, **fields):
        """
        Update the draft for a template in a workspace.
        Raises ValueError if no draft exists.
        """
        draft = self.get_draft(template, workspace)
        if not draft:
            raise ValueError(f"No draft found for template {template.id}")

        for field, value in fields.items():
            setattr(draft, field, value)

        draft.content_hash = draft.compute_content_hash()
        draft.save()
        return draft


class VersionedEntityMixin(models.Model):
    """
    Abstract base class for all workspace-versioned entities.

    Provides:
    - workspace: ForeignKey to the workspace containing this entity
    - version: NULL for drafts, positive integer for committed versions
    - content_hash: SHA-256 hash of semantic content for change detection
    - published_at: Timestamp when the version was committed
    - created_at/updated_at: Standard timestamps

    Subclasses must:
    1. Implement get_hashable_content() returning a dict of semantic fields
    2. Define TEMPLATE_FK_NAME class attribute for manager methods
    3. Add a ForeignKey to their template model
    4. Add a UniqueConstraint for (template, workspace) where version IS NULL
    5. Add a UniqueConstraint for (template, workspace, version) where version IS NOT NULL
       to prevent duplicate version numbers under concurrent commits
    """

    class Meta:
        abstract = True

    workspace = models.ForeignKey(
        "workspace.Workspace",
        on_delete=models.CASCADE,
        related_name="%(class)s_set",
        db_index=True,
    )

    version = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_index=True,
        help_text="NULL for drafts, version number for committed versions",
    )

    content_hash = models.CharField(
        max_length=64, blank=True, help_text="SHA-256 hash of semantic content"
    )

    published_at = models.DateTimeField(
        null=True, blank=True, help_text="When this version was committed"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_draft(self) -> bool:
        """Return True if this entity is a draft (version is NULL)."""
        return self.version is None

    @property
    def is_committed(self) -> bool:
        """Return True if this entity is a committed version."""
        return self.version is not None

    @staticmethod
    def hash_content(content: dict) -> str:
        """Compute SHA-256 hash of a content dict.

        JSON-serialized with sorted keys for deterministic output.
        Usable both from model instances and raw dicts (e.g. during import).
        """
        return hashlib.sha256(
            json.dumps(content, sort_keys=True, default=str).encode()
        ).hexdigest()

    def compute_content_hash(self) -> str:
        """Compute SHA-256 hash using this instance's get_hashable_content()."""
        return self.hash_content(self.get_hashable_content())

    def get_hashable_content(self) -> dict[str, Any]:
        """
        Return dict of fields to include in content hash.

        Subclasses must override this method to return a dictionary containing
        the semantic fields that should be used for change detection.
        """
        raise NotImplementedError("Subclasses must implement get_hashable_content()")
