"""
Base Git Serializer - Common functionality for all entity serializers.

Provides:
- Python module loading with proper sys.path/sys.modules isolation
- Markdown to BlockNote conversion
- YAML/JSON file reading
- Schema extraction from Pydantic models
- AST-based decorator parsing
- Validation helpers
"""

import ast
import importlib.util
import json
import sys
from abc import ABC, abstractmethod
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generic, List, Optional, Set, TypeVar

import yaml

from logger import GlobalLogger
from node_utils.blocknote import MarkdownInput, markdown_to_blocks

# =============================================================================
# Validation Helpers
# =============================================================================


def require_git_name(data: Dict[str, Any], source_path: Path, entity_type: str) -> str:
    """
    Validate that git_name is present and return it.

    Args:
        data: Dict containing the data (YAML, frontmatter, etc.)
        source_path: Path to the source file (for error messages)
        entity_type: Type of entity (for error messages)

    Returns:
        The git_name value

    Raises:
        ValueError: If git_name is missing
    """
    git_name = data.get("git_name")
    if not git_name:
        raise ValueError(f"{entity_type} missing required 'git_name' field in {source_path}")
    return git_name


def discover_files(
    directory: Path,
    extensions: List[str],
    skip_prefixes: tuple = (".", "__"),
) -> List[Path]:
    """
    Discover files recursively, filtering hidden and dunder directories.

    Args:
        directory: Root directory to scan
        extensions: File extensions to match (e.g., [".yaml", ".yml"])
        skip_prefixes: Prefixes to skip in path parts (default: hidden and dunder)

    Returns:
        Sorted list of matching file paths
    """
    if not directory.exists():
        return []

    paths: List[Path] = []
    for ext in extensions:
        pattern = f"*{ext}" if ext.startswith(".") else f"*.{ext}"
        for file_path in sorted(directory.rglob(pattern)):
            relative_parts = file_path.relative_to(directory).parts
            if any(part.startswith(skip_prefixes) for part in relative_parts):
                continue
            paths.append(file_path)

    return paths


T = TypeVar("T")


class BaseGitSerializer(ABC, Generic[T]):
    """
    Base class for all git entity serializers.

    Subclasses should implement:
    - discover(): Find all entities of this type in the repo
    - read_one(path): Read a single entity from disk
    - validate(data): Validate the serialized data
    """

    def __init__(self, repo_root: Path):
        """
        Initialize the serializer.

        Args:
            repo_root: Path to the repository root directory
        """
        self.repo_root = Path(repo_root)
        self._markdown_cache: Dict[Path, Dict] = {}

    @abstractmethod
    def discover(self) -> List[Path]:
        """
        Discover all entities of this type in the repository.

        Returns:
            List of paths to entity directories/files
        """
        pass

    @abstractmethod
    def read_one(self, entity_path: Path) -> T:
        """
        Read a single entity from the filesystem.

        Args:
            entity_path: Path to the entity directory/file

        Returns:
            Serialized entity data
        """
        pass

    def read_all(self) -> tuple[List[T], List[Dict[str, Any]]]:
        """
        Discover and read all entities of this type.

        Returns:
            Tuple of (entities, errors)
        """
        entities: List[T] = []
        errors: List[Dict[str, Any]] = []

        for entity_path in self.discover():
            try:
                entity_data = self.read_one(entity_path)
                entities.append(entity_data)
            except Exception as e:
                GlobalLogger.error(f"Failed to read {entity_path}: {e}")
                errors.append({
                    "type": self.entity_type,
                    "id": entity_path.name,
                    "error": str(e),
                })

        return entities, errors

    @property
    @abstractmethod
    def entity_type(self) -> str:
        """Return the entity type name (e.g., 'agent', 'shared_policy')."""
        pass

    # =========================================================================
    # Module Loading Utilities
    # =========================================================================

    @contextmanager
    def python_import_context(self, *additional_paths: Path):
        """
        Context manager for safely importing Python modules.

        Temporarily adds paths to sys.path and cleans up sys.modules
        after the import to prevent module caching issues.

        Also saves and restores the main codebase's `shared` module to prevent
        conflicts with team repo's `shared/` directory (agent.py imports like
        "from shared.actions import ..." need the team's shared/, not the main
        codebase's shared/).

        Args:
            *additional_paths: Additional paths to add to sys.path

        Usage:
            with self.python_import_context(agent_dir):
                module = self._load_module(agent_py_path)
        """
        # Always include repo root for shared imports
        paths_to_add = [str(self.repo_root)]
        paths_to_add.extend(str(p) for p in additional_paths)

        # Track what we add so we can clean up
        paths_added = []
        for path in paths_to_add:
            if path not in sys.path:
                sys.path.insert(0, path)
                paths_added.append(path)

        # Track modules before import
        modules_before = set(sys.modules.keys())

        # Save and remove main codebase's shared module to prevent conflicts
        # when team repos have their own shared/ directory
        saved_shared_modules = {
            k: sys.modules.pop(k)
            for k in list(sys.modules.keys())
            if k == "shared" or k.startswith("shared.")
        }

        try:
            yield
        finally:
            # Clean up sys.path
            for path in paths_added:
                if path in sys.path:
                    sys.path.remove(path)

            # Clean up modules that were added during import
            modules_after = set(sys.modules.keys())
            for mod_name in modules_after - modules_before:
                if mod_name in sys.modules:
                    del sys.modules[mod_name]

            # Restore main codebase's shared modules
            sys.modules.update(saved_shared_modules)

    def load_python_module(self, file_path: Path, module_name: Optional[str] = None):
        """
        Load a Python module from a file path.

        Args:
            file_path: Path to the .py file
            module_name: Optional custom module name (auto-generated if not provided)

        Returns:
            The loaded module
        """
        if module_name is None:
            module_name = f"{file_path.stem}_{id(file_path)}"

        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load spec from {file_path}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        return module

    # =========================================================================
    # File Reading Utilities
    # =========================================================================

    def read_yaml(self, file_path: Path) -> Dict[str, Any]:
        """Read and parse a YAML file."""
        with file_path.open(encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def read_json(self, file_path: Path) -> Dict[str, Any]:
        """Read and parse a JSON file."""
        with file_path.open(encoding="utf-8") as f:
            return json.load(f)

    def read_text(self, file_path: Path) -> str:
        """Read a text file."""
        return file_path.read_text(encoding="utf-8")

    # =========================================================================
    # AST/Decorator Parsing Utilities
    # =========================================================================

    def parse_decorator_kwargs(
        self, source_code: str, decorator_name: str
    ) -> Dict[str, Any]:
        """
        Parse a decorator to extract its keyword arguments.

        Handles both @decorator_name(...) and @module.decorator_name(...) forms.

        Args:
            source_code: Python source code containing the decorator
            decorator_name: Name of the decorator to find (e.g., "code_block")

        Returns:
            Dict with keyword argument names and values
        """
        try:
            tree = ast.parse(source_code)
        except SyntaxError:
            return {}

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call):
                    func = decorator.func
                    # Check @decorator_name(...)
                    if isinstance(func, ast.Name) and func.id == decorator_name:
                        return self._extract_decorator_kwargs(decorator)
                    # Check @module.decorator_name(...)
                    if isinstance(func, ast.Attribute) and func.attr == decorator_name:
                        return self._extract_decorator_kwargs(decorator)

        return {}

    def _extract_decorator_kwargs(self, call_node: ast.Call) -> Dict[str, Any]:
        """Extract keyword arguments from a decorator call AST node."""
        result = {}
        for keyword in call_node.keywords:
            if keyword.arg and isinstance(keyword.value, ast.Constant):
                result[keyword.arg] = keyword.value.value
        return result

    # =========================================================================
    # Markdown Utilities
    # =========================================================================

    def markdown_to_blocknote(
        self,
        file_path: Path,
        *,
        strip_frontmatter: bool = False,
        use_cache: bool = True,
    ) -> Optional[Dict]:
        """
        Convert a Markdown file to BlockNote JSON format.

        Args:
            file_path: Path to the markdown file
            strip_frontmatter: Whether to strip YAML frontmatter
            use_cache: Whether to use cached results

        Returns:
            BlockNote JSON dict or None if file doesn't exist
        """
        if not file_path.exists():
            return None

        if use_cache and file_path in self._markdown_cache:
            return self._markdown_cache[file_path]

        content = self.read_text(file_path)

        if strip_frontmatter:
            _, content = self.split_frontmatter(content)

        try:
            results = markdown_to_blocks([MarkdownInput(markdown=content)])
            if not results:
                return None
            
            blocks = results[0]
            # Check if conversion failed (error dict)
            if isinstance(blocks, dict) and blocks.get("success") is False:
                GlobalLogger.error(f"Markdown conversion failed for {file_path}: {blocks.get('error', 'Unknown error')}")
                return None
            
            result = {
                "name": file_path.stem,
                "blocks": blocks if isinstance(blocks, list) else [],
            }

            if use_cache:
                self._markdown_cache[file_path] = result

            return result
        except Exception as e:
            GlobalLogger.error(f"Failed to convert markdown {file_path}: {e}")
            return None

    def split_frontmatter(self, markdown: str) -> tuple[Optional[Dict], str]:
        """
        Split YAML frontmatter from markdown content.

        Args:
            markdown: Raw markdown string

        Returns:
            Tuple of (frontmatter_dict, body_content)
        """
        if not markdown or not markdown.startswith("---"):
            return None, markdown

        lines = markdown.split("\n")
        end_index = None

        for i, line in enumerate(lines[1:], start=1):
            stripped = line.strip()
            if stripped == "---" or stripped == "...":
                # Check it's not indented (inside a block scalar)
                if not line.startswith(" ") and not line.startswith("\t"):
                    end_index = i
                    break

        if end_index is None:
            return None, markdown

        frontmatter_text = "\n".join(lines[1:end_index])
        body = "\n".join(lines[end_index + 1:])

        try:
            frontmatter = yaml.safe_load(frontmatter_text)
            if frontmatter is not None and not isinstance(frontmatter, dict):
                raise ValueError("Frontmatter must be a YAML mapping")
            return frontmatter or {}, body
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid frontmatter YAML: {e}")

    # =========================================================================
    # Batch Operations
    # =========================================================================

    def batch_convert_markdown(
        self,
        paths: List[Path],
        frontmatter_paths: Optional[Set[Path]] = None,
    ) -> Dict[Path, Dict]:
        """
        Convert multiple markdown files to BlockNote in a single batch.

        More efficient than calling markdown_to_blocknote repeatedly.
        Individual file errors (e.g., invalid frontmatter) are logged and skipped,
        allowing the batch to continue processing other files.

        Args:
            paths: List of markdown file paths
            frontmatter_paths: Set of paths that have frontmatter to strip

        Returns:
            Dict mapping file paths to BlockNote dicts
        """
        frontmatter_paths = frontmatter_paths or set()
        inputs = []
        path_list = []

        for path in paths:
            if not path.exists():
                continue

            try:
                content = self.read_text(path)
                if path in frontmatter_paths:
                    _, content = self.split_frontmatter(content)

                path_list.append(path)
                inputs.append(MarkdownInput(markdown=content))
            except Exception as e:
                # Log error and skip this file, don't abort the entire batch
                GlobalLogger.error(f"Failed to read/parse {path} for batch conversion: {e}")
                continue

        if not inputs:
            return {}

        try:
            blocks_result = markdown_to_blocks(inputs)
            result = {}
            for i, blocks in enumerate(blocks_result):
                if i < len(path_list):
                    path = path_list[i]
                    # Check if blocks is an error dict
                    if isinstance(blocks, dict) and blocks.get("success") is False:
                        # Skip error results
                        continue
                    result[path] = {
                        "name": path.stem,
                        "blocks": blocks if isinstance(blocks, list) else [],
                    }
            return result
        except Exception as e:
            GlobalLogger.error(f"Batch markdown conversion failed: {e}")
            return {}

    # =========================================================================
    # Write Utilities
    # =========================================================================

    def _dump_yaml(self, obj: Any, path: Path) -> None:
        """Write object as YAML file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(obj, f, sort_keys=False, default_flow_style=False, allow_unicode=True)

    def _write_text(self, content: str, path: Path) -> None:
        """Write text content to a file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
