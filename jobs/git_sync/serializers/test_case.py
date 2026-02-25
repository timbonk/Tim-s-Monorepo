"""
Test Case Serializer - Handles reading AND writing test case entities.

Test cases define sample conversations and expected behaviors for agent testing.
They live in shared/test_cases/ directory with YAML files containing:
- git_name: Stable identifier for git sync (required)
- name: Human-readable test case name
- sample_conversation: List of messages (user/assistant pairs)
- when_to_fail: Failure conditions

Note: Test case assignments are managed in Giga Support UI only, not synced via git.

Entity Identifier
-----------------
Test cases use `git_name` as their identifier. The git_name:
- Must be unique within the organization
- Is used as the filename ({git_name}.yaml)
- Should be URL-safe (lowercase, hyphens, no spaces)

Example: git_name="happy-path-test" -> shared/test_cases/happy-path-test.yaml

Uses TestCase Pydantic model for validation.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.schemas.litmus import TestCase

from git_sync.serializers.base import BaseGitSerializer, discover_files
from git_sync.serializers.constants import (
    DEFAULT_MAX_STEPS,
    DEFAULT_SIMULATIONS_PER_RUN,
    SHARED_DIR,
    TEST_CASES_SUBDIR,
)
from logger import GlobalLogger


class TestCaseSerializer(BaseGitSerializer[Dict[str, Any]]):
    """
    Serializer for test case entities.

    Discovers test cases by scanning shared/test_cases/ directory for YAML files.
    Uses TestCase Pydantic model for validation.

    Note: Assignments are managed in UI only, not included in git sync.
    """

    @property
    def entity_type(self) -> str:
        return "test_case"

    def discover(self) -> List[Path]:
        """
        Discover all test case YAML files.

        Scans shared/test_cases/ for all *.yaml and *.yml files
        (supports subdirectories for user organization).

        Returns:
            List of paths to test case YAML files
        """
        test_cases_dir = self.repo_root / SHARED_DIR / TEST_CASES_SUBDIR
        test_paths = discover_files(test_cases_dir, [".yaml", ".yml"])
        GlobalLogger.info(f"Discovered {len(test_paths)} test cases")
        return test_paths

    def read_one(self, yaml_path: Path, yaml_data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Read a single test case from the filesystem and validate using Pydantic.

        Args:
            yaml_path: Path to the test case YAML file
            yaml_data: Pre-loaded YAML data (optional, will load if not provided)

        Returns:
            Serialized test case data ready for import (TestCase schema)
        """
        if yaml_data is None:
            if not yaml_path.exists():
                raise ValueError(f"Test case file not found: {yaml_path}")
            yaml_data = self.read_yaml(yaml_path)

        # Validate YAML content is a dict
        if yaml_data is None:
            yaml_data = {}
        if not isinstance(yaml_data, dict):
            raise ValueError(
                f"Invalid test case file {yaml_path.name}: expected YAML dict, got {type(yaml_data).__name__}"
            )

        # git_name defaults to filename stem if not provided
        git_name = yaml_data.get("git_name") or yaml_path.stem

        # Build test case with defaults using Pydantic model
        test_case = TestCase(
            id=yaml_data.get("id"),
            name=yaml_data.get("name", ""),
            git_name=git_name,
            description=yaml_data.get("description") or "",
            user_scenario_guide=yaml_data.get("user_scenario_guide") or "",
            when_to_fail=yaml_data.get("when_to_fail") or [],
            max_steps=yaml_data.get("max_steps") or DEFAULT_MAX_STEPS,
            simulations_per_run=yaml_data.get("simulations_per_run") or DEFAULT_SIMULATIONS_PER_RUN,
            tags=yaml_data.get("tags") or [],
            metadata=yaml_data.get("metadata") or {},
            sample_conversation=yaml_data.get("sample_conversation") or [],
        )

        GlobalLogger.info(f"Read test case '{test_case.name}' ({test_case.git_name})")

        # Return as dict for compatibility with import_test_case_data
        result = test_case.model_dump()
        # Preserve assignments from git when explicitly present in YAML.
        # Write path remains UI-managed and excludes assignments.
        if "assignments" in yaml_data:
            result["assignments"] = yaml_data.get("assignments") or []
        result["_source_path"] = str(yaml_path)
        return result

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_one(
        self,
        data: Dict[str, Any],
        output_dir: Path,
        agent_name_lookup: Dict[str, str],
    ) -> None:
        """
        Write a test case to the filesystem as a YAML file.

        Test cases are stored as flat files in shared/test_cases/{git_name}.yaml.
        Existing files are found via rglob to preserve user's directory organization.

        Note: Assignments are managed in UI only, not written to git.

        Args:
            data: Test case data dict with name, git_name, etc.
            output_dir: Repository root directory
            agent_name_lookup: Dict mapping agent_template_id to agent git_name (unused, kept for interface)
        """
        test_case_name = data["name"]
        test_case_id = data.get("id")

        git_name = data.get("git_name")
        if not git_name:
            raise ValueError(f"Test case '{test_case_name}' is missing required git_name")

        test_cases_dir = output_dir / SHARED_DIR / TEST_CASES_SUBDIR
        test_cases_dir.mkdir(parents=True, exist_ok=True)

        # Find existing file by git_name and update in place (preserves user's directory organization)
        existing = list(test_cases_dir.rglob(f"{git_name}.yaml"))
        output_path = existing[0] if existing else test_cases_dir / f"{git_name}.yaml"

        test_case = TestCase(
            id=test_case_id,
            git_name=git_name,
            name=test_case_name,
            description=data.get("description", ""),
            user_scenario_guide=data.get("user_scenario_guide", ""),
            when_to_fail=data.get("when_to_fail", []),
            max_steps=data.get("max_steps", DEFAULT_MAX_STEPS),
            simulations_per_run=data.get("simulations_per_run", DEFAULT_SIMULATIONS_PER_RUN),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
            sample_conversation=data.get("sample_conversation", []),
        )

        # Serialize to dict, excluding None values for cleaner YAML
        yaml_data = test_case.model_dump(exclude_none=True)
        self._dump_yaml(yaml_data, output_path)

        GlobalLogger.info(
            f"Wrote test case '{test_case_name}' ({git_name}) to {output_path.relative_to(output_dir)}"
        )
