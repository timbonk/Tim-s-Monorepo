from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple

from agents.git_sync.exceptions import ValidationError

from agents.git_sync.constants import ImportStatus
from shared.utils.git_utils import GIT_NAME_PATTERN
from workspace.models import Workspace


class ResourceImporter(ABC):
    """Base class for importing resources from git sync JSON data.

    Subclasses implement validate() and import_resource() for each resource type.
    Common params (org_id, team_id, workspace) become instance state.
    """

    _UNSET = object()

    def __init__(self, org_id: str, team_id: str):
        self.org_id = org_id
        self.team_id = team_id
        self._workspace = self._UNSET

    @property
    def workspace(self):
        if self._workspace is self._UNSET:
            self._workspace = Workspace.objects.filter(
                team_id=self.team_id, is_default=True
            ).first()
        return self._workspace

    def extract_git_name(self, data: Dict[str, Any]) -> str:
        """Extract and validate git_name from import data.

        Raises ValidationError if git_name is missing or not valid kebab-case.
        """
        git_name = (data.get("git_name") or "").strip()
        if not git_name:
            raise ValidationError("git_name is required for import")
        if not GIT_NAME_PATTERN.fullmatch(git_name):
            raise ValidationError(
                "git_name must be lowercase kebab-case (letters, numbers, hyphens)"
            )
        return git_name

    @abstractmethod
    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate import data and return extracted fields."""
        ...

    @abstractmethod
    def resolve_template(self, **kwargs) -> Optional[Any]:
        """Look up an existing template within org/team.

        Subclasses define their own lookup parameters, e.g.:
          - ActionImporter.resolve_template(name="my-action")
          - AgentImporter.resolve_template(git_name="my-agent")

        Returns the template instance, or None if not found.
        """
        ...

    @abstractmethod
    def import_resource(
        self, data: Dict[str, Any], track_new_ids: Optional[Dict[str, Any]] = None
    ) -> Tuple[Any, ImportStatus]:
        """Import a single resource. Returns (instance, status)."""
        ...
