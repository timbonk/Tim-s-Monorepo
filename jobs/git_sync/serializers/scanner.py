"""
YAML Scanner - K8s-style entity discovery by scanning all YAMLs.

Instead of hardcoding directory structures, we:
1. Scan ALL *.yaml files in the repo
2. Check for a 'kind' field to determine entity type
3. Route to the appropriate serializer

This allows entities to live anywhere and makes adding new types trivial.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from git_sync.serializers.constants import (
    CODE_SUBDIR,
    ENTITY_KINDS,
    INIT_PY,
    POLICIES_SUBDIR,
    SHARED_DIR,
    SKIP_DIRS,
    SKIP_YAML_FILES,
    TEST_CASES_SUBDIR,
)
from logger import GlobalLogger


@dataclass
class RepoFileDiscovery:
    """Single-pass discovery output reused across serializer phases."""

    yaml_paths: List[Path] = field(default_factory=list)
    markdown_paths: List[Path] = field(default_factory=list)
    shared_policy_paths: List[Path] = field(default_factory=list)
    shared_code_dirs: List[Path] = field(default_factory=list)
    test_case_paths: List[Path] = field(default_factory=list)


class YAMLScanner:
    """
    Scans a repository for YAML files and categorizes them by kind.

    Usage:
        scanner = YAMLScanner("/path/to/repo")
        entities = scanner.scan()
        # Returns: {
        #     "agent": [(yaml_data, path), ...],
        #     "shared_policy": [(yaml_data, path), ...],
        #     "test_case": [(yaml_data, path), ...],
        # }
    """

    def __init__(self, repo_root: Path | str):
        self.repo_root = Path(repo_root)

    def scan(
        self,
        discovery: Optional[RepoFileDiscovery] = None,
    ) -> Dict[str, List[Tuple[Dict[str, Any], Path]]]:
        """
        Scan all YAML files and categorize by kind.

        Returns:
            Dict mapping kind -> list of (yaml_content, file_path) tuples
        """
        entities: Dict[str, List[Tuple[Dict, Path]]] = {
            kind: [] for kind in ENTITY_KINDS
        }

        # Also track unknown kinds for debugging
        unknown: List[Tuple[Dict, Path]] = []

        if discovery is None:
            discovery = self.discover_repo_files()
        yaml_files = discovery.yaml_paths
        GlobalLogger.info(f"Found {len(yaml_files)} YAML files to scan")

        for yaml_path in yaml_files:
            try:
                content = self._read_yaml(yaml_path)
                if content is None:
                    continue

                kind = self._detect_kind(content, yaml_path)
                if kind is None:
                    continue

                if kind in ENTITY_KINDS:
                    entities[kind].append((content, yaml_path))
                else:
                    unknown.append((content, yaml_path))
                    GlobalLogger.warning(f"Unknown kind '{kind}' in {yaml_path}")

            except Exception as e:
                GlobalLogger.error(f"Failed to read {yaml_path}: {e}")

        # Log summary
        for kind, items in entities.items():
            if items:
                GlobalLogger.info(f"Found {len(items)} {kind}(s)")

        return entities

    def discover_repo_files(self) -> RepoFileDiscovery:
        """
        Walk the repo once and collect all file sets used by validation/import.

        This replaces repeated filesystem traversals in scanner and repo serializer.
        """
        yaml_paths: List[Path] = []
        yml_paths: List[Path] = []
        markdown_paths: List[Path] = []
        shared_policy_paths: List[Path] = []
        shared_code_dirs: set[Path] = set()
        test_case_yaml_paths: List[Path] = []
        test_case_yml_paths: List[Path] = []

        shared_policies_dir = self.repo_root / SHARED_DIR / POLICIES_SUBDIR
        test_cases_dir = self.repo_root / SHARED_DIR / TEST_CASES_SUBDIR
        # Preserve legacy discovery semantics for markdown/shared resources:
        # old rglob/discover_files behavior still traversed directories such as
        # node_modules/, venv/, and giga/ for non-YAML paths. Only these dirs
        # were always excluded across all old discovery paths.
        universally_prunable_dirs = {".git", "__pycache__", ".venv"}

        for root, dirs, files in os.walk(self.repo_root):
            # Prune only directories that old behavior never surfaced.
            dirs[:] = [d for d in dirs if d not in universally_prunable_dirs]

            root_path = Path(root)
            for file_name in files:
                file_path = root_path / file_name
                suffix = file_path.suffix.lower()
                rel_parts = file_path.relative_to(self.repo_root).parts

                if suffix in (".yaml", ".yml"):
                    if file_name not in SKIP_YAML_FILES and not any(skip in rel_parts for skip in SKIP_DIRS):
                        if suffix == ".yaml":
                            yaml_paths.append(file_path)
                        else:
                            yml_paths.append(file_path)

                    if self._is_test_case_path(file_path, test_cases_dir):
                        if suffix == ".yaml":
                            test_case_yaml_paths.append(file_path)
                        else:
                            test_case_yml_paths.append(file_path)

                if suffix == ".md":
                    if not any(part.startswith((".", "__")) for part in rel_parts):
                        markdown_paths.append(file_path)
                    if self._is_shared_policy_path(file_path, shared_policies_dir):
                        shared_policy_paths.append(file_path)

                if file_name == INIT_PY and self._is_shared_code_init(file_path):
                    shared_code_dirs.add(file_path.parent)

        return RepoFileDiscovery(
            yaml_paths=sorted(yaml_paths) + sorted(yml_paths),
            markdown_paths=sorted(markdown_paths),
            shared_policy_paths=sorted(shared_policy_paths),
            shared_code_dirs=sorted(shared_code_dirs),
            test_case_paths=sorted(test_case_yaml_paths) + sorted(test_case_yml_paths),
        )

    def _find_yaml_files(self) -> List[Path]:
        """Backward-compatible helper retained for existing call sites/tests."""
        return self.discover_repo_files().yaml_paths

    def _is_shared_policy_path(self, path: Path, policies_dir: Path) -> bool:
        """Match shared policy discovery semantics (recursive + hidden/dunder skip)."""
        if not path.is_relative_to(policies_dir):
            return False
        relative_parts = path.relative_to(policies_dir).parts
        return not any(part.startswith((".", "__")) for part in relative_parts)

    def _is_test_case_path(self, path: Path, test_cases_dir: Path) -> bool:
        """Match shared test case discovery semantics (recursive + hidden/dunder skip)."""
        if not path.is_relative_to(test_cases_dir):
            return False
        relative_parts = path.relative_to(test_cases_dir).parts
        return not any(part.startswith((".", "__")) for part in relative_parts)

    def _is_shared_code_init(self, path: Path) -> bool:
        """
        Match shared code discovery semantics (direct child dirs with __init__.py).
        """
        rel_parts = path.relative_to(self.repo_root).parts
        return (
            len(rel_parts) == 4
            and rel_parts[0] == SHARED_DIR
            and rel_parts[1] == CODE_SUBDIR
            and rel_parts[3] == INIT_PY
            and not rel_parts[2].startswith((".", "__"))
        )

    def _read_yaml(self, path: Path) -> Optional[Dict[str, Any]]:
        """Read and parse a YAML file."""
        try:
            with path.open(encoding="utf-8") as f:
                content = yaml.safe_load(f)
                if isinstance(content, dict):
                    return content
                return None
        except yaml.YAMLError:
            return None

    def _detect_kind(self, content: Dict[str, Any], path: Path) -> Optional[str]:
        """
        Detect the entity kind from YAML content.

        Requires explicit 'kind' field - no inference. All entity YAMLs must
        declare their type explicitly (e.g., kind: agent, kind: shared_policy).
        """
        if "kind" not in content:
            return None

        return content["kind"].lower()


def scan_repo(repo_root: Path | str) -> Dict[str, List[Tuple[Dict[str, Any], Path]]]:
    """
    Convenience function to scan a repo.

    Usage:
        entities = scan_repo("/path/to/repo")
        for yaml_data, path in entities["agent"]:
            print(f"Found agent at {path}")
    """
    return YAMLScanner(repo_root).scan()
