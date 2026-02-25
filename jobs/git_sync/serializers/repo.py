"""
Repo Serializer - K8s-style entity processing.

Scans all YAMLs, routes by 'kind' field, processes with appropriate serializer.
Provides both read_all() for importing and write_all() for exporting.
"""

import time
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from git_sync.serializers.agent import AgentSerializer
from git_sync.serializers.base import require_git_name
from git_sync.serializers.codegen import sanitize_python_identifier
from git_sync.serializers.constants import (
    AGENTS_DIR,
    CODE_SUBDIR,
    DEFAULT_CODE_KIND,
    DEFAULT_POLICY_TYPE,
    INIT_PY,
    POLICIES_SUBDIR,
    SHARED_DIR,
    TEST_CASES_SUBDIR,
)
from git_sync.serializers.scanner import RepoFileDiscovery, YAMLScanner
from git_sync.serializers.shared_action import ActionSerializer
from git_sync.serializers.shared_code import SharedCodeSerializer
from git_sync.serializers.shared_policy import SharedPolicySerializer
from git_sync.serializers.test_case import TestCaseSerializer
from logger import GlobalLogger


class RepoSerializer:
    """
    Main serializer for git repositories using K8s-style YAML scanning.

    Instead of hardcoded directory structures, we:
    1. Scan ALL *.yaml files in the repo
    2. Check 'kind' field to determine entity type
    3. Route to appropriate serializer

    Usage:
        serializer = RepoSerializer("/path/to/repo")
        data = serializer.read_all()
    """

    def __init__(self, repo_root: Path | str):
        self.repo_root = Path(repo_root)
        self.scanner = YAMLScanner(self.repo_root)

        # Specialized serializers for each entity type
        self._agent_serializer = AgentSerializer(self.repo_root)
        self._shared_code_serializer = SharedCodeSerializer(self.repo_root)
        self._shared_policy_serializer = SharedPolicySerializer(self.repo_root)
        self._test_case_serializer = TestCaseSerializer(self.repo_root)

        # Registry of processors for each kind
        self._processors: Dict[str, Callable] = {
            "agent": self._process_agent,
            "shared_policy": self._process_shared_policy,
            "shared_code": self._process_shared_code,
            "test_case": self._process_test_case,
        }

    def read_all(self, skip_blocknote: bool = False) -> Dict[str, Any]:
        """
        Scan and process all entities in the repository.

        Uses a two-pass approach for markdown conversion:
        1. Collect all markdown paths that need conversion
        2. Batch convert all paths in a single Node.js subprocess
        3. Process entities using preconverted data

        Args:
            skip_blocknote: If True, skip markdown-to-BlockNote conversion (for validation)

        Returns:
            Dict with all entities ready for import
        """
        GlobalLogger.info(f"Scanning repository: {self.repo_root}")

        result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "actions": [],
            "errors": [],
        }

        # Load shared actions from shared/actions.py (agent-agnostic)
        action_serializer = ActionSerializer(self.repo_root)
        result["actions"] = action_serializer.read_all()

        # Phase: yaml_scan + repo file discovery (single filesystem walk)
        phase_start = time.perf_counter()
        discovery = self.scanner.discover_repo_files()
        entities = self.scanner.scan(discovery=discovery)
        yaml_scan_duration = time.perf_counter() - phase_start

        # =====================================================================
        # Phase: markdown_glob — collect all markdown files for batch conversion
        # =====================================================================
        phase_start = time.perf_counter()
        all_markdown_paths = discovery.markdown_paths

        # Only strip frontmatter from shared policies directory - agent policies don't
        # have frontmatter and stripping could cause silent content loss. Example: if an
        # agent policy starts with '---' (horizontal rule), has '# Heading' (YAML comment),
        # and ends with '---', the content between gets stripped because yaml.safe_load
        # returns None for YAML comments, bypassing the dict type check.
        shared_policies_dir = self.repo_root / SHARED_DIR / POLICIES_SUBDIR
        frontmatter_paths: set[Path] = {
            p for p in all_markdown_paths
            if p.is_relative_to(shared_policies_dir)
        }
        markdown_glob_duration = time.perf_counter() - phase_start

        GlobalLogger.info(f"Collected {len(all_markdown_paths)} markdown files for batch conversion")

        # =====================================================================
        # Phase: blocknote_convert — batch convert all markdown files
        # =====================================================================
        phase_start = time.perf_counter()
        preconverted: Dict[Path, Dict] = {}
        blocknote_convert_duration = None
        if skip_blocknote:
            GlobalLogger.info("Skipping BlockNote conversion (skip_blocknote=True)")
        elif all_markdown_paths:
            GlobalLogger.info(f"Batch converting {len(all_markdown_paths)} markdown files...")
            preconverted = self._agent_serializer.batch_convert_markdown(
                all_markdown_paths,
                frontmatter_paths,
            )
            GlobalLogger.info(f"Batch conversion complete: {len(preconverted)} files converted")
            blocknote_convert_duration = round(time.perf_counter() - phase_start, 3)

        # =====================================================================
        # Phase: entity_process — process entities using preconverted data
        # =====================================================================
        phase_start = time.perf_counter()
        for kind, items in entities.items():
            processor = self._processors.get(kind)
            if not processor:
                continue

            for yaml_data, yaml_path in items:
                try:
                    # Pass preconverted to processors that need it
                    if kind in ("agent", "shared_policy"):
                        processed = processor(
                            yaml_data,
                            yaml_path,
                            preconverted,
                            skip_blocknote=skip_blocknote,
                        )
                    else:
                        processed = processor(yaml_data, yaml_path)
                    if processed:
                        result_key = self._kind_to_result_key(kind)
                        result[result_key].append(processed)
                except Exception as e:
                    GlobalLogger.error(f"Failed to process {yaml_path}: {e}")
                    result["errors"].append({
                        "type": kind,
                        "path": str(yaml_path),
                        "error": str(e),
                    })
        entity_process_duration = time.perf_counter() - phase_start

        # Phase: shared_resources — scan shared code, policies, test cases
        phase_start = time.perf_counter()
        self._scan_shared_resources(
            result,
            preconverted,
            discovery=discovery,
            skip_blocknote=skip_blocknote,
        )
        shared_resources_duration = time.perf_counter() - phase_start

        # Extract nested actions from agents
        for agent in result["agents"]:
            agent_actions = agent.pop("_actions_from_apis", [])
            for action in agent_actions:
                # Use git_name for agent reference - importer resolves to agent_template_id
                action["agent_git_name"] = agent.get("git_name")
                result["actions"].append(action)

        self._log_summary(result)

        yaml_scan_s = round(yaml_scan_duration, 3)
        markdown_glob_s = round(markdown_glob_duration, 3)
        blocknote_s = blocknote_convert_duration or 0
        entity_s = round(entity_process_duration, 3)
        shared_s = round(shared_resources_duration, 3)
        total_s = round(yaml_scan_s + markdown_glob_s + blocknote_s + entity_s + shared_s, 3)

        GlobalLogger.info(
            f"RepoSerializer.read_all completed in {total_s}s "
            f"(yaml_scan={yaml_scan_s}s, markdown_glob={markdown_glob_s}s, "
            f"blocknote_convert={blocknote_s}s, entity_process={entity_s}s, "
            f"shared_resources={shared_s}s)",
        )

        return result

    def _kind_to_result_key(self, kind: str) -> str:
        """Map entity kind to result dict key."""
        return {
            "agent": "agents",
            "shared_policy": "shared_policies",
            "shared_code": "shared_code",
            "test_case": "test_cases",
        }.get(kind, f"{kind}s")

    # =========================================================================
    # Entity Processors
    # =========================================================================

    def _process_agent(
        self,
        yaml_data: Dict,
        yaml_path: Path,
        preconverted: Optional[Dict[Path, Dict]] = None,
        skip_blocknote: bool = False,
    ) -> Dict[str, Any]:
        """
        Process an agent entity by delegating to AgentSerializer.

        The agent directory is the parent of the YAML file.
        """
        agent_dir = yaml_path.parent
        return self._agent_serializer.read_one(
            agent_dir,
            yaml_data,
            preconverted,
            skip_blocknote=skip_blocknote,
        )

    def _process_shared_policy(
        self,
        yaml_data: Dict,
        yaml_path: Path,
        preconverted: Optional[Dict[Path, Dict]] = None,
        skip_blocknote: bool = False,
    ) -> Dict[str, Any]:
        """Process a shared policy entity defined via YAML."""
        policy_dir = yaml_path.parent

        git_name = require_git_name(yaml_data, yaml_path, "shared_policy.yaml")

        # Look for markdown content
        policy_md = policy_dir / f"{policy_dir.name}.md"
        blocknote = None
        if policy_md.exists():
            if preconverted is not None and policy_md in preconverted:
                blocknote = preconverted[policy_md]
            elif skip_blocknote:
                blocknote = None
            else:
                blocknote = self._shared_policy_serializer.markdown_to_blocknote(
                    policy_md, strip_frontmatter=True
                )

        return {
            "kind": "shared_policy",
            "git_name": git_name,
            "name": yaml_data.get("name", git_name),
            "policy_type": yaml_data.get("policy_type", DEFAULT_POLICY_TYPE),
            "description": yaml_data.get("description", ""),
            "blocks_snapshot": blocknote or {"blocks": []},
            "_source_path": str(yaml_path),
        }

    def _process_shared_code(self, yaml_data: Dict, yaml_path: Path) -> Dict[str, Any]:
        """Process a shared code entity."""
        code_dir = yaml_path.parent

        git_name = require_git_name(yaml_data, yaml_path, "shared_code.yaml")

        result = {
            "_entity_type": "shared_code",  # Entity discriminator (not compared)
            "git_name": git_name,
            "name": yaml_data.get("name", git_name),
            "description": yaml_data.get("description", ""),
            # code block kind: executable_block, webhook, etc. (compared field)
            "kind": yaml_data.get("kind", yaml_data.get("code_type", DEFAULT_CODE_KIND)),
            "_source_path": str(yaml_path),
        }

        # Load code from __init__.py or specified file
        code_file = yaml_data.get("code_file", INIT_PY)
        code_path = code_dir / code_file
        if code_path.exists():
            result["code"] = code_path.read_text(encoding="utf-8")

        return result

    def _process_test_case(self, yaml_data: Dict, yaml_path: Path) -> Dict[str, Any]:
        """
        Process a test case entity by delegating to TestCaseSerializer.
        """
        return self._test_case_serializer.read_one(yaml_path, yaml_data)

    def _scan_shared_resources(
        self,
        result: Dict[str, Any],
        preconverted: Optional[Dict[Path, Dict]] = None,
        discovery: Optional[RepoFileDiscovery] = None,
        skip_blocknote: bool = False,
    ) -> None:
        """
        Scan shared code, shared policy, and test case directories.

        - shared/code/*/__init__.py (Python with @code_block decorator)
        - shared/policies/**/*.md (Markdown with frontmatter, supports nested folders)
        - shared/test_cases/**/*.yaml (Test case YAML files with TestCase schema)
        """
        # Track paths already processed via YAML to avoid duplicates
        processed_paths = {
            item.get("_source_path") for item in result["shared_code"]
        } | {
            item.get("_source_path") for item in result["shared_policies"]
        } | {
            item.get("_source_path") for item in result["test_cases"]
        }

        # Track shared code directories already processed (for duplicate detection)
        # YAML-defined shared code uses YAML file path, decorator-based uses __init__.py path
        # Normalize by checking directory paths to catch duplicates
        processed_code_dirs = {
            str(Path(item.get("_source_path", "")).parent)
            for item in result["shared_code"]
            if item.get("_source_path")
        }

        # Scan shared code (Python files with @code_block decorators)
        shared_code_dirs = (
            discovery.shared_code_dirs if discovery is not None
            else self._shared_code_serializer.discover()
        )
        for code_dir in shared_code_dirs:
            source_path = str(code_dir / INIT_PY)
            # Check both exact path match and directory match to avoid duplicates
            if source_path in processed_paths or str(code_dir) in processed_code_dirs:
                continue
            try:
                code_data = self._shared_code_serializer.read_one(code_dir)
                code_data["_source_path"] = source_path
                result["shared_code"].append(code_data)
            except Exception as e:
                GlobalLogger.error(f"Failed to read shared code {code_dir}: {e}")
                result["errors"].append({
                    "type": "shared_code",
                    "path": str(code_dir),
                    "error": str(e),
                })

        # Scan shared policies (Markdown files with frontmatter)
        shared_policy_paths = (
            discovery.shared_policy_paths if discovery is not None
            else self._shared_policy_serializer.discover()
        )
        for policy_path in shared_policy_paths:
            source_path = str(policy_path)
            if source_path in processed_paths:
                continue
            try:
                policy_data = self._shared_policy_serializer.read_one(
                    policy_path,
                    preconverted,
                    skip_blocknote=skip_blocknote,
                )
                policy_data["_source_path"] = source_path
                result["shared_policies"].append(policy_data)
            except Exception as e:
                GlobalLogger.error(f"Failed to read shared policy {policy_path}: {e}")
                result["errors"].append({
                    "type": "shared_policy",
                    "path": str(policy_path),
                    "error": str(e),
                })

        # Scan test cases (YAML files in shared/test_cases/ directory)
        test_case_paths = (
            discovery.test_case_paths if discovery is not None
            else self._test_case_serializer.discover()
        )
        for test_path in test_case_paths:
            source_path = str(test_path)
            if source_path in processed_paths:
                continue
            try:
                test_data = self._test_case_serializer.read_one(test_path)
                result["test_cases"].append(test_data)
            except Exception as e:
                GlobalLogger.error(f"Failed to read test case {test_path}: {e}")
                result["errors"].append({
                    "type": "test_case",
                    "path": str(test_path),
                    "error": str(e),
                })

    def _log_summary(self, result: Dict) -> None:
        """Log processing summary."""
        GlobalLogger.info(
            f"Processed: {len(result['agents'])} agents, "
            f"{len(result['shared_policies'])} shared policies, "
            f"{len(result['shared_code'])} shared code, "
            f"{len(result['test_cases'])} test cases, "
            f"{len(result['actions'])} actions, "
            f"{len(result['errors'])} errors"
        )

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_all(
        self,
        export_data: Dict[str, Any],
        output_dir: Path,
    ) -> Dict[str, Any]:
        """
        Write all entities to the filesystem.

        Orchestrates all serializers in the correct order:
        1. Copy SDK
        2. Export actions (get symbol maps)
        3. Export shared code
        4. Export agents (with policy conversions)
        5. Export shared policies (with conversions)
        6. Export test cases
        7. Batch process all BlockNote conversions
        8. Create __init__.py files

        Args:
            export_data: Data from giga_support.get_team_export_data()
            output_dir: Directory to write files to

        Returns:
            Summary dict with counts and errors
        """
        from git_sync.repo_writer import (
            BlockNoteConversion,
            _batch_dump_blocknotes_as_markdown,
            _remove_legacy_giga_sdk,
            _write_agents_md,
            _write_giga_config,
            _write_gitignore,
            _write_python_version,
            _write_requirements_txt,
            add_export_error,
        )

        GlobalLogger.info(f"Exporting team data to {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)

        summary = {
            "agent_count": 0,
            "shared_policy_count": 0,
            "shared_code_count": 0,
            "action_count": 0,
            "test_case_count": 0,
            "errors": [],
        }

        # Step 1: Build lookup maps
        shared_policy_lookup = {
            policy["template_id"]: policy["git_name"]
            for policy in export_data.get("shared_policies", [])
        }
        shared_code_lookup = {
            code.get("template_id"): sanitize_python_identifier(code.get("name", ""))
            for code in export_data.get("shared_code", [])
            if code.get("template_id") and code.get("name")
        }

        # Map shared_code_template_id -> agents using it (for variable annotations)
        shared_code_to_agents: Dict[str, List[Dict[str, Any]]] = {}
        for agent_data in export_data.get("agents", []):
            agent_name = agent_data.get("name", "")
            variable_store_schema = agent_data.get("variable_store_schema", {})
            shared_code_list = agent_data.get("shared_code", []) or agent_data.get("shared_code_template_ids", [])
            for sc in shared_code_list:
                template_id = sc.get("template_id") if isinstance(sc, dict) else sc
                if template_id:
                    if template_id not in shared_code_to_agents:
                        shared_code_to_agents[template_id] = []
                    shared_code_to_agents[template_id].append({
                        "agent_name": agent_name,
                        "variable_store_schema": variable_store_schema,
                    })

        # Map agent_template_id -> git_name (for test cases)
        agent_name_lookup = {
            agent_data.get("agent_template_id"): agent_data.get("git_name") or agent_data.get("name")
            for agent_data in export_data.get("agents", [])
            if agent_data.get("agent_template_id") and (agent_data.get("git_name") or agent_data.get("name"))
        }

        # Step 2: Ensure shared package exists
        self._ensure_shared_package(output_dir)

        # Step 3: Export actions (returns symbol maps)
        actions = export_data.get("actions", [])
        action_serializer = ActionSerializer(self.repo_root)
        action_name_to_symbol = action_serializer.write_all(actions, output_dir)
        summary["action_count"] = len(actions)

        # Step 4: Export shared code
        shared_code_list = export_data.get("shared_code", [])
        successfully_exported_code = []
        for code_data in shared_code_list:
            try:
                template_id = code_data.get("template_id", "")
                agents_using = shared_code_to_agents.get(template_id, [])
                self._shared_code_serializer.write_one(code_data, output_dir, agents_using)
                summary["shared_code_count"] += 1
                successfully_exported_code.append(code_data)
            except Exception as e:
                template_id = code_data.get("template_id")
                code_name = code_data.get("name", "unknown")
                GlobalLogger.error(
                    f"Failed to export shared code '{code_name}' ({template_id}): {e}",
                    extra={"traceback": traceback.format_exc()},
                )
                add_export_error(summary, "shared_code", e, item_id=template_id, item_name=code_name)

        # Step 5: Export agents and collect policy conversions
        all_conversions: List[BlockNoteConversion] = []
        agents = export_data.get("agents", [])
        for agent_data in agents:
            try:
                policy_conversions = self._agent_serializer.write_one(
                    agent_data,
                    output_dir,
                    shared_code_lookup,
                    action_name_to_symbol,
                    shared_policy_lookup,
                )
                all_conversions.extend(policy_conversions)
                summary["agent_count"] += 1
            except Exception as e:
                agent_id = agent_data.get("agent_id")
                agent_name = agent_data.get("name", "unknown")
                GlobalLogger.error(
                    f"Failed to export agent '{agent_name}' ({agent_id}): {e}",
                    extra={"traceback": traceback.format_exc()},
                )
                add_export_error(summary, "agent", e, item_id=agent_id, item_name=agent_name)

        # Step 6: Export shared policies and collect conversions
        shared_policies = export_data.get("shared_policies", [])
        for policy_data in shared_policies:
            try:
                conversion = self._shared_policy_serializer.write_one(policy_data, output_dir)
                all_conversions.append(conversion)
                summary["shared_policy_count"] += 1
            except Exception as e:
                template_id = policy_data.get("template_id")
                policy_name = policy_data.get("name", "unknown")
                GlobalLogger.error(
                    f"Failed to export shared policy '{policy_name}' ({template_id}): {e}",
                    extra={"traceback": traceback.format_exc()},
                )
                add_export_error(summary, "shared_policy", e, item_id=template_id, item_name=policy_name)

        # Step 7: Export test cases
        test_cases = export_data.get("test_cases", [])
        for test_case_data in test_cases:
            try:
                self._test_case_serializer.write_one(test_case_data, output_dir, agent_name_lookup)
                summary["test_case_count"] += 1
            except Exception as e:
                test_case_id = test_case_data.get("id")
                test_case_name = test_case_data.get("name", "unknown")
                GlobalLogger.error(
                    f"Failed to export test case '{test_case_name}' ({test_case_id}): {e}",
                    extra={"traceback": traceback.format_exc()},
                )
                add_export_error(summary, "test_case", e, item_id=test_case_id, item_name=test_case_name)

        # Step 8: Batch process all BlockNote conversions
        if all_conversions:
            try:
                GlobalLogger.info(f"Processing {len(all_conversions)} BlockNote conversions in one batch")
                conversion_errors = _batch_dump_blocknotes_as_markdown(all_conversions)

                for err in conversion_errors:
                    path = err["path"]
                    error_type = "shared_policy_conversion" if "/shared/policies/" in path else "agent_policy_conversion"
                    summary["errors"].append({
                        "type": error_type,
                        "path": path,
                        "error": err["error"],
                    })
            except Exception as e:
                GlobalLogger.error(
                    f"Failed batch conversion of {len(all_conversions)} BlockNote documents: {e}",
                    extra={"traceback": traceback.format_exc()},
                )
                add_export_error(summary, "blocknote_batch_conversion", e)

        # Step 9: Create __init__.py files for successful exports
        if successfully_exported_code:
            self._create_shared_init_files(output_dir, successfully_exported_code)

        # Step 10: Clean up legacy SDK and write project files
        # Backward compatibility: Remove old bundled giga/ directory before writing new config
        _remove_legacy_giga_sdk(output_dir)
        _write_agents_md(output_dir)
        _write_gitignore(output_dir)
        _write_requirements_txt(output_dir)
        _write_python_version(output_dir)
        _write_giga_config(output_dir, team_id=export_data["team_id"], org_id=export_data["org_id"])

        GlobalLogger.info(
            f"Export complete: {summary['agent_count']} agents, "
            f"{summary['shared_policy_count']} shared policies, "
            f"{summary['shared_code_count']} shared code blocks, "
            f"{summary['action_count']} actions, "
            f"{summary['test_case_count']} test cases"
        )

        return summary

    def _ensure_shared_package(self, output_dir: Path) -> None:
        """Ensure shared package exists with __init__.py."""
        init_path = output_dir / SHARED_DIR / "__init__.py"
        init_path.parent.mkdir(parents=True, exist_ok=True)
        if not init_path.exists():
            init_path.write_text('"""Shared resources for agents."""\n', encoding="utf-8")

    def _create_shared_init_files(
        self,
        output_dir: Path,
        shared_code_list: List[Dict[str, Any]],
    ) -> None:
        """Create __init__.py files for shared and shared/code directories."""
        shared_dir = output_dir / SHARED_DIR
        code_dir = shared_dir / CODE_SUBDIR

        # shared/__init__.py
        shared_init_lines = [
            '"""Shared resources for agents."""',
            '',
            '# Import all shared code blocks',
        ]
        for code_data in shared_code_list:
            name = code_data.get("name", "")
            if name:
                sanitized_name = sanitize_python_identifier(name)
                shared_init_lines.append(f'from shared.code.{sanitized_name} import {sanitized_name}')

        shared_init_lines.append('')
        shared_init_lines.append('__all__ = [')
        for code_data in shared_code_list:
            name = code_data.get("name", "")
            if name:
                sanitized_name = sanitize_python_identifier(name)
                shared_init_lines.append(f'    "{sanitized_name}",')
        shared_init_lines.append(']')
        shared_init_lines.append('')

        (shared_dir / "__init__.py").write_text('\n'.join(shared_init_lines), encoding="utf-8")

        # shared/code/__init__.py
        code_init_lines = [
            '"""Shared code blocks."""',
            '',
        ]
        for code_data in shared_code_list:
            name = code_data.get("name", "")
            if name:
                sanitized_name = sanitize_python_identifier(name)
                code_init_lines.append(f'from .{sanitized_name} import {sanitized_name}')

        code_init_lines.append('')
        code_init_lines.append('__all__ = [')
        for code_data in shared_code_list:
            name = code_data.get("name", "")
            if name:
                sanitized_name = sanitize_python_identifier(name)
                code_init_lines.append(f'    "{sanitized_name}",')
        code_init_lines.append(']')
        code_init_lines.append('')

        code_dir.mkdir(parents=True, exist_ok=True)
        (code_dir / "__init__.py").write_text('\n'.join(code_init_lines), encoding="utf-8")

    def _update_shared_init_files(self, output_dir: Path) -> None:
        """
        Update __init__.py files based on existing shared code directories.

        Scans shared/code/ for directories with __init__.py and regenerates
        the import statements. Used for incremental sync when adding/deleting
        shared code blocks.
        """
        shared_dir = output_dir / SHARED_DIR
        code_dir = shared_dir / CODE_SUBDIR

        # Ensure directories exist
        shared_dir.mkdir(parents=True, exist_ok=True)
        code_dir.mkdir(parents=True, exist_ok=True)

        # Find all valid shared code directories (those with __init__.py)
        code_names = []
        if code_dir.exists():
            for func_dir in sorted(code_dir.iterdir()):
                if not func_dir.is_dir():
                    continue
                if func_dir.name.startswith((".", "__")):
                    continue
                if (func_dir / INIT_PY).exists():
                    code_names.append(func_dir.name)

        # Generate shared/__init__.py
        shared_init_lines = [
            '"""Shared resources for agents."""',
            '',
        ]
        if code_names:
            shared_init_lines.append('# Import all shared code blocks')
            for name in code_names:
                shared_init_lines.append(f'from shared.code.{name} import {name}')
            shared_init_lines.append('')
            shared_init_lines.append('__all__ = [')
            for name in code_names:
                shared_init_lines.append(f'    "{name}",')
            shared_init_lines.append(']')
        shared_init_lines.append('')
        (shared_dir / "__init__.py").write_text('\n'.join(shared_init_lines), encoding="utf-8")

        # Generate shared/code/__init__.py
        code_init_lines = [
            '"""Shared code blocks."""',
            '',
        ]
        if code_names:
            for name in code_names:
                code_init_lines.append(f'from .{name} import {name}')
            code_init_lines.append('')
            code_init_lines.append('__all__ = [')
            for name in code_names:
                code_init_lines.append(f'    "{name}",')
            code_init_lines.append(']')
        code_init_lines.append('')
        (code_dir / "__init__.py").write_text('\n'.join(code_init_lines), encoding="utf-8")

    # =========================================================================
    # Single Resource Operations (for incremental sync)
    # =========================================================================

    def write_one(
        self,
        resource_type: str,
        data: Dict[str, Any],
        output_dir: Path,
    ) -> None:
        """
        Write a single resource to the filesystem.

        Args:
            resource_type: Type of resource (agent, shared_policy, shared_code, action, test_case)
            data: Resource data dict
            output_dir: Repository root directory
        """
        from git_sync.repo_writer import _batch_dump_blocknotes_as_markdown

        output_dir = Path(output_dir)

        if resource_type == "agent":
            # Build shared_code_lookup from provided agent data (template_id -> sanitized name)
            from git_sync.serializers.codegen import sanitize_python_identifier

            shared_code_lookup = {}
            for sc in data.get("shared_code", []):
                if isinstance(sc, dict):
                    template_id = sc.get("template_id")
                    name = sc.get("name")
                    if template_id and name:
                        shared_code_lookup[template_id] = sanitize_python_identifier(name)

            policy_conversions = self._agent_serializer.write_one(
                data,
                output_dir,
                shared_code_lookup,
                action_name_to_symbol={},
                shared_policy_lookup={},
            )
            if policy_conversions:
                _batch_dump_blocknotes_as_markdown(policy_conversions)

        elif resource_type == "shared_policy":
            conversion = self._shared_policy_serializer.write_one(data, output_dir)
            _batch_dump_blocknotes_as_markdown([conversion])

        elif resource_type == "shared_code":
            self._shared_code_serializer.write_one(data, output_dir, agents_using=[])
            self._update_shared_init_files(output_dir)

        elif resource_type == "action":
            # Actions are all in one file - need to read existing, merge, write
            action_serializer = ActionSerializer(output_dir)
            existing_actions = action_serializer.read_all()

            # Find and replace or append
            action_name = data.get("name")
            updated = False
            for i, existing in enumerate(existing_actions):
                if existing.get("name") == action_name:
                    existing_actions[i] = data
                    updated = True
                    break
            if not updated:
                existing_actions.append(data)

            action_serializer.write_all(existing_actions, output_dir)

        elif resource_type == "test_case":
            self._test_case_serializer.write_one(data, output_dir, agent_name_lookup={})

        else:
            raise ValueError(f"Unknown resource type: {resource_type}")

        GlobalLogger.info(f"Wrote {resource_type}: {data.get('name') or data.get('git_name')}")

    def delete_one(
        self,
        resource_type: str,
        identifier: str,
        output_dir: Path,
    ) -> bool:
        """
        Delete a single resource from the filesystem.

        Args:
            resource_type: Type of resource
            identifier: Resource identifier (git_name for most, name for actions)
            output_dir: Repository root directory

        Returns:
            True if resource was deleted, False if not found
        """
        import shutil

        output_dir = Path(output_dir)

        if resource_type == "agent":
            agent_dir = output_dir / AGENTS_DIR / identifier
            if agent_dir.exists():
                shutil.rmtree(agent_dir)
                GlobalLogger.info(f"Deleted agent: {identifier}")
                return True

        elif resource_type == "shared_policy":
            # Shared policies can be in nested dirs - search by git_name
            for policy_path in self._shared_policy_serializer.discover():
                try:
                    policy_data = self._shared_policy_serializer.read_one(policy_path)
                    if policy_data.get("git_name") == identifier:
                        policy_path.unlink()
                        GlobalLogger.info(f"Deleted shared policy: {identifier}")
                        return True
                except Exception:
                    continue

        elif resource_type == "shared_code":
            # Folder names are sanitized Python identifiers
            sanitized_name = sanitize_python_identifier(identifier)
            code_dir = output_dir / SHARED_DIR / CODE_SUBDIR / sanitized_name
            if code_dir.exists():
                shutil.rmtree(code_dir)
                self._update_shared_init_files(output_dir)
                GlobalLogger.info(f"Deleted shared code: {identifier}")
                return True

        elif resource_type == "action":
            # Actions are in one file - read, filter out, rewrite
            action_serializer = ActionSerializer(output_dir)
            existing_actions = action_serializer.read_all()
            filtered = [a for a in existing_actions if a.get("name") != identifier]

            if len(filtered) < len(existing_actions):
                action_serializer.write_all(filtered, output_dir)
                GlobalLogger.info(f"Deleted action: {identifier}")
                return True

        elif resource_type == "test_case":
            # Test cases can be in subdirectories, search recursively
            test_cases_dir = output_dir / SHARED_DIR / TEST_CASES_SUBDIR
            if test_cases_dir.exists():
                matches = list(test_cases_dir.rglob(f"{identifier}.yaml"))
                if matches:
                    matches[0].unlink()
                    GlobalLogger.info(f"Deleted test case: {identifier}")
                    return True

        GlobalLogger.warning(f"Resource not found for deletion: {resource_type}/{identifier}")
        return False
