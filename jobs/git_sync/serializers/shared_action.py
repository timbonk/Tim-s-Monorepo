"""
Action Serializer - Handles reading AND writing shared action entities.

Shared actions are API endpoints that can be used by agents.
They live in shared/actions.py with api() function calls.

Entity Identifier
-----------------
Actions use the `name` field as their identifier (not git_name).
The name MUST be a valid Python identifier since it's used as the variable name.

Example:
    get_user = api(
        name="get_user",  # <-- This is the identifier
        url="https://api.example.com/user",
        ...
    )

 Note: This serializer has a different interface than BaseGitSerializer:
- discover() returns [actions.py] (single file containing multiple actions)
- read_one() returns List[Dict] not Dict (one file → multiple entities)
- read_all() returns List[Dict] not tuple (for simplicity, errors are raised)
- write_all() writes all actions to one file and returns an action_name → symbol map

This is intentional because shared/actions.py is a single file with many actions.
RepoSerializer handles this by calling read_all() directly.
"""

import json
import traceback
from pathlib import Path
from typing import Any, Dict, List, Tuple

from shared.utils.git_utils import to_git_name

from git_sync.serializers.base import BaseGitSerializer
from git_sync.serializers.codegen import (
    escape_string,
    generate_pydantic_model,
    is_valid_python_identifier,
    sanitize_python_identifier,
    to_class_name,
)
from git_sync.serializers.constants import ACTIONS_FILE, SHARED_DIR
from logger import GlobalLogger


class ActionSerializer(BaseGitSerializer[Dict[str, Any]]):
    """
    Serializer for shared action entities.

    Discovers actions by loading shared/actions.py and extracting ApiAction instances.
    """

    @property
    def entity_type(self) -> str:
        return "action"

    def discover(self) -> List[Path]:
        """
        Discover the shared actions file.

        Returns:
            List containing the actions.py path if it exists, empty list otherwise
        """
        actions_py = self.repo_root / SHARED_DIR / ACTIONS_FILE
        if actions_py.exists():
            return [actions_py]
        return []

    def read_one(self, actions_py: Path) -> List[Dict[str, Any]]:
        """
        Read all actions from shared/actions.py.

        Note: Unlike other serializers, this returns a List because
        shared/actions.py can contain multiple actions.

        Args:
            actions_py: Path to the shared/actions.py file

        Returns:
            List of serialized action data dicts
        """
        if not actions_py.exists():
            return []

        try:
            with self.python_import_context():
                module = self.load_python_module(actions_py, "shared_actions_module")

                # Find all ApiAction instances (objects with to_dict and method attributes)
                actions = []
                for name in dir(module):
                    obj = getattr(module, name)
                    if hasattr(obj, "to_dict") and hasattr(obj, "method"):
                        action_data = obj.to_dict()

                        # name is required - it's the identifier for actions (must be valid Python identifier)
                        action_name = action_data.get("name")
                        if not action_name:
                            raise ValueError(
                                f"Action '{name}' in {actions_py} missing required 'name' field"
                            )

                        # git_name is the stable identifier for matching across git ↔ DB.
                        # Old exports or hand-written files may lack it, so derive from name.
                        # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
                        if not action_data.get("git_name"):
                            action_data["git_name"] = to_git_name(action_name)

                        actions.append(action_data)

                GlobalLogger.info(f"Discovered {len(actions)} actions from {actions_py}")
                return actions

        except Exception as e:
            GlobalLogger.error(
                f"Failed to import {ACTIONS_FILE}: {e}\n"
                f"Traceback: {traceback.format_exc()}"
            )
            raise

    def read_all(self) -> List[Dict[str, Any]]:
        """
        Read all actions from the repository.

        Returns:
            List of all action data dicts
        """
        actions = []
        for actions_py in self.discover():
            try:
                actions.extend(self.read_one(actions_py))
            except Exception as e:
                GlobalLogger.error(f"Failed to read actions from {actions_py}: {e}")
        return actions

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_all(
        self,
        actions: List[Dict[str, Any]],
        output_dir: Path,
    ) -> Dict[str, str]:
        """
        Write all actions to shared/actions.py.

        All actions go in a single file, so this is write_all() not write_one().
        Returns lookup maps for agents to resolve action references.

        Args:
            actions: List of action data dicts
            output_dir: Repository root directory

        Returns:
            Dict mapping action_name -> python symbol
        """
        shared_dir = output_dir / SHARED_DIR
        shared_dir.mkdir(parents=True, exist_ok=True)
        actions_path = shared_dir / ACTIONS_FILE

        if not actions:
            if actions_path.exists():
                actions_path.unlink()
            return {}

        action_entries, name_to_symbol = self._build_action_symbols(actions)
        content = self._build_actions_py(action_entries)
        self._write_text(content, actions_path)

        GlobalLogger.info(f"Wrote {len(actions)} actions to {actions_path}")
        return name_to_symbol

    def _build_action_symbols(
        self,
        actions: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
        """Assign unique Python symbols for actions."""
        used: set = set()
        action_entries = []
        action_name_to_symbol: Dict[str, str] = {}

        for idx, action in enumerate(actions):
            name = action.get("name", "")
            base = sanitize_python_identifier(name) if name else "action"
            if not is_valid_python_identifier(base):
                base = "action"

            symbol = base
            if symbol in used:
                suffix_seed = action.get("id") or str(idx + 1)
                suffix = sanitize_python_identifier(suffix_seed) or str(idx + 1)
                symbol = f"{base}_{suffix}"
                counter = 2
                while symbol in used:
                    symbol = f"{base}_{counter}"
                    counter += 1

            used.add(symbol)

            if name and name not in action_name_to_symbol:
                action_name_to_symbol[name] = symbol

            action_entries.append({"action": action, "symbol": symbol})

        return action_entries, action_name_to_symbol

    def _build_actions_py(self, action_entries: List[Dict[str, Any]]) -> str:
        """Build shared/actions.py content."""
        has_any_schema = any(
            "properties" in (entry["action"].get("input_schema") or {})
            for entry in action_entries
        )

        lines = ['"""Shared API action definitions."""', '']

        if has_any_schema:
            lines.append('from pydantic import BaseModel, Field')
            lines.append('from typing import Any, List, Optional')
            lines.append('')

        lines.append('from giga import api')
        lines.append('')

        # Generate Pydantic models
        for entry in action_entries:
            action = entry["action"]
            symbol = entry["symbol"]
            input_schema = action.get("input_schema") or {}
            if "properties" in input_schema:
                class_name = to_class_name(symbol) + "InputSchema"
                pydantic_code = generate_pydantic_model(input_schema, class_name)
                lines.append(pydantic_code)
                lines.append('')

        # Generate api() calls
        for entry in action_entries:
            action = entry["action"]
            symbol = entry["symbol"]
            name = action.get("name", symbol)
            description = action.get("description", "")
            method = action.get("method", "GET")
            url = action.get("url", "")
            headers = action.get("headers", [])
            input_schema = action.get("input_schema") or {}
            has_schema = "properties" in input_schema
            schema_class = to_class_name(symbol) + "InputSchema" if has_schema else None

            lines.append(f'# Action: {name}')
            lines.append(f'{symbol} = api(')
            lines.append(f'    name="{escape_string(name)}",')
            lines.append(f'    url="{escape_string(url)}",')
            lines.append(f'    description="{escape_string(description)}",')
            lines.append(f'    method="{method}",')
            if headers:
                lines.append(f'    headers={json.dumps(headers)},')
            if schema_class:
                lines.append(f'    input_schema={schema_class},')
            lines.append(')')
            lines.append('')

        lines.append('__all__ = [')
        for entry in action_entries:
            lines.append(f'    "{entry["symbol"]}",')
        lines.append(']')
        lines.append('')

        return '\n'.join(lines)
