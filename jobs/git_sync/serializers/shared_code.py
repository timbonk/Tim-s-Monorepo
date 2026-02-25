"""
Shared Code Serializer - Handles reading AND writing shared code entities.

Shared code blocks are reusable Python functions that can be used by multiple agents.
They live in shared/code/{code_name}/ with:
- __init__.py: Contains the @code_block decorated function
- input_schema.py: Optional Pydantic schema for input validation

Entity Identifier
-----------------
Shared code uses the folder name as its identifier (the `name` field).
The folder name MUST be a valid Python identifier (e.g., `calculate_total`, not `calculate-total`).

Example structure:
    shared/code/calculate_total/__init__.py  -> name = "calculate_total"
    shared/code/format_date/__init__.py      -> name = "format_date"
"""

import ast
import shutil
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.utils.git_utils import to_git_name

from git_sync.schema_converter import get_class_name_from_filename, pydantic_file_to_json_schema
from git_sync.serializers.base import BaseGitSerializer
from git_sync.serializers.codegen import (
    JSON_TO_PYDANTIC_TYPE,
    JSON_TO_PYTHON_TYPE,
    escape_string,
    normalize_json_type,
    sanitize_python_identifier,
    to_class_name,
)
from git_sync.serializers.constants import (
    CODE_SUBDIR,
    DEFAULT_CODE_KIND,
    INIT_PY,
    INPUT_SCHEMA_PY,
    SHARED_DIR,
)
from logger import GlobalLogger


class SharedCodeSerializer(BaseGitSerializer[Dict[str, Any]]):
    """
    Serializer for shared code block entities.

    Discovers shared code by scanning shared/code/*/__init__.py.
    """

    @property
    def entity_type(self) -> str:
        return "shared_code"

    def discover(self) -> List[Path]:
        """
        Discover all shared code directories.

        Returns:
            List of shared code directory paths
        """
        code_dir = self.repo_root / SHARED_DIR / CODE_SUBDIR
        if not code_dir.exists():
            return []

        code_dirs = []
        for func_dir in sorted(code_dir.iterdir()):
            if not func_dir.is_dir():
                continue
            if func_dir.name.startswith((".", "__")):
                continue
            # Check for __init__.py
            init_py = func_dir / INIT_PY
            if init_py.exists():
                code_dirs.append(func_dir)

        GlobalLogger.info(f"Discovered {len(code_dirs)} shared code blocks")
        return code_dirs

    def read_one(self, code_dir: Path) -> Dict[str, Any]:
        """
        Read a single shared code block from the filesystem.

        Args:
            code_dir: Path to the shared code directory

        Returns:
            Serialized shared code data
        """
        init_py = code_dir / INIT_PY
        if not init_py.exists():
            raise ValueError(f"{INIT_PY} not found in {code_dir}")

        source_code = self.read_text(init_py)

        # Parse decorator metadata using base class method
        decorator_meta = self.parse_decorator_kwargs(source_code, "code_block")

        # Extract function name and body
        func_name, func_body = self._extract_decorated_function(source_code)

        # name is the folder name (Python identifier, e.g. calculate_total)
        name = code_dir.name

        # git_name is the stable identifier for matching across git <-> DB.
        # Derived from folder name: calculate_total -> calculate-total.
        # TODO: Remove this derivation once all git repos include git_name in metadata.
        git_name = to_git_name(name)

        result = {
            "name": name,
            "git_name": git_name,
            "kind": decorator_meta.get("kind", DEFAULT_CODE_KIND),
            "description": decorator_meta.get("description", ""),
            "code": func_body,
        }

        # Load input schema - try inline first, then fall back to separate file
        # Class name convention: {CodeName}InputSchema (e.g., CalculateTotalInputSchema)
        class_name = f"{get_class_name_from_filename(name)}InputSchema"

        # First try inline schema from __init__.py
        input_schema = self._extract_inline_schema(source_code, class_name)

        # Fall back to separate input_schema.py file
        if not input_schema:
            schema_path = code_dir / INPUT_SCHEMA_PY
            if schema_path.exists():
                schema_code = self.read_text(schema_path)
                input_schema = pydantic_file_to_json_schema(schema_code, class_name)

        if input_schema:
            result["input_schema"] = input_schema

        return result

    def _extract_inline_schema(self, source_code: str, class_name: str) -> Optional[Dict[str, Any]]:
        """Extract inline Pydantic schema from source code if class exists."""
        if f"class {class_name}" not in source_code:
            return None
        return pydantic_file_to_json_schema(source_code, class_name)

    def _extract_decorated_function(self, source_code: str) -> tuple[Optional[str], str]:
        """
        Extract the function name and body from @code_block decorated function.

        Returns:
            Tuple of (function_name, function_body_code)
        """
        try:
            tree = ast.parse(source_code)
        except SyntaxError:
            return None, source_code

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            # Check if decorated with @code_block
            has_code_block = False
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call):
                    if isinstance(decorator.func, ast.Name) and decorator.func.id == "code_block":
                        has_code_block = True
                        break
                    if isinstance(decorator.func, ast.Attribute) and decorator.func.attr == "code_block":
                        has_code_block = True
                        break
                elif isinstance(decorator, ast.Name) and decorator.id == "code_block":
                    has_code_block = True
                    break

            if has_code_block:
                # Extract just the function body
                func_body = self._extract_function_body(source_code, node.name)
                return node.name, func_body

        return None, source_code

    def _extract_function_body(self, source_code: str, function_name: str) -> str:
        """Extract the body of a function by name."""
        try:
            tree = ast.parse(source_code)
        except SyntaxError:
            return source_code

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
                # Get the source lines for the function body
                lines = source_code.split("\n")

                # Check if first statement is a docstring (ast.Expr containing ast.Constant)
                # Skip docstrings to match old behavior
                if (node.body and isinstance(node.body[0], ast.Expr) and
                    isinstance(node.body[0].value, ast.Constant)):
                    # Docstring present, start from next statement
                    if len(node.body) > 1:
                        body_start = node.body[1].lineno - 1
                    else:
                        # Function only has docstring, no body
                        return ""
                else:
                    body_start = node.body[0].lineno - 1

                body_end = node.body[-1].end_lineno

                body_lines = lines[body_start:body_end]
                body_code = "\n".join(body_lines)

                # Dedent the body
                return textwrap.dedent(body_code)

        return source_code

    # =========================================================================
    # Write Operations
    # =========================================================================

    def write_one(
        self,
        data: Dict[str, Any],
        output_dir: Path,
        agents_using: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """
        Write a shared code block to the filesystem.

        Creates shared/code/{name}/__init__.py with:
        - Module-level variable annotations (union from agents using this block)
        - Pydantic InputSchema class (if input_schema has properties)
        - @code_block decorator with kind, description
        - The async function with code

        Args:
            data: Shared code data dict with name, code, kind, etc.
            output_dir: Repository root directory
            agents_using: List of agents using this code block (for variable annotations)
        """
        code_name = data["name"]
        sanitized_name = sanitize_python_identifier(code_name)
        code_dir = output_dir / SHARED_DIR / CODE_SUBDIR / sanitized_name

        try:
            code_dir.mkdir(parents=True, exist_ok=True)
            init_content = self._build_init_py(data, agents_using or [], sanitized_name)
            self._write_text(init_content, code_dir / INIT_PY)
            GlobalLogger.info(f"Wrote shared code '{code_name}' to {code_dir}")
        except Exception:
            # Clean up empty directory on failure
            if code_dir.exists() and not any(code_dir.iterdir()):
                shutil.rmtree(code_dir)
            raise

    def _build_init_py(
        self,
        data: Dict[str, Any],
        agents_using: List[Dict[str, Any]],
        sanitized_name: str,
    ) -> str:
        """Build __init__.py content for shared code module."""
        code_name = sanitized_name  # Use sanitized name to match directory name
        kind = data.get("kind", DEFAULT_CODE_KIND)
        description = data.get("description", "")
        code_body = data.get("code", "")
        input_schema = data.get("input_schema") or {}

        has_input_schema = bool(input_schema.get("properties"))
        input_schema_class = to_class_name(code_name) + "InputSchema" if has_input_schema else None

        lines = [
            '"""',
            f'Shared Code: {code_name}',
            '"""',
            '',
            '# Default imports',
            'import json',
            'import httpx',
            'import asyncio',
            'from typing import Any, Dict, List, Optional',
            '',
        ]

        if has_input_schema:
            lines.append('from pydantic import BaseModel, Field')
            lines.append('')

        lines.append('from giga import code_block')
        lines.append('')

        # Variable annotations from agents using this block
        if agents_using:
            annotations = self._generate_variable_annotations(agents_using)
            if annotations:
                agent_names = [a["agent_name"] for a in agents_using if a.get("agent_name")]
                lines.append('# --- Variable Store ---')
                lines.append(f'# Variables available from agents: {", ".join(agent_names)}')
                lines.extend(annotations)
                lines.append('# --- End Variable Store ---')
                lines.append('')

        # Pydantic model for input schema
        if has_input_schema and input_schema_class:
            lines.append(self._generate_pydantic_model(input_schema, input_schema_class))
            lines.append('')

        # Function parameters
        params = self._schema_to_params(input_schema) if has_input_schema else ""

        # Decorator
        lines.append('@code_block(')
        lines.append(f'    kind="{kind}",')
        lines.append(f'    description="{escape_string(description)}",')
        if input_schema_class:
            lines.append(f'    input_schema={input_schema_class},')
        lines.append(')')

        # Function definition
        lines.append(f'async def {code_name}({params}) -> dict:')
        if code_body.strip():
            for line in code_body.split('\n'):
                lines.append(f'    {line}' if line.strip() else '')
        else:
            lines.append('    pass')

        lines.append('')
        return '\n'.join(lines)

    def _generate_variable_annotations(self, agents_using: List[Dict[str, Any]]) -> List[str]:
        """Generate union variable annotations from all agents using this block."""
        all_vars: Dict[str, Dict[str, Any]] = {}
        agent_count = len(agents_using)

        for agent_info in agents_using:
            agent_name = agent_info.get("agent_name", "")
            schema = agent_info.get("variable_store_schema") or {}
            properties = schema.get("properties", {})

            for prop_name, prop_schema in properties.items():
                prop_type = normalize_json_type(prop_schema.get("type", "string"))
                python_type = JSON_TO_PYTHON_TYPE.get(prop_type, "Any")
                description = prop_schema.get("description", "")

                if prop_name not in all_vars:
                    all_vars[prop_name] = {"type": python_type, "agents": [], "description": description}
                all_vars[prop_name]["agents"].append(agent_name)

        if not all_vars:
            return []

        lines = []
        for var_name, var_info in all_vars.items():
            python_type = var_info["type"]
            agent_names = var_info["agents"]
            description = var_info["description"]

            if len(agent_names) < agent_count:
                python_type = f"Optional[{python_type}]"

            agents_str = ", ".join(agent_names)
            if description:
                lines.append(f'{var_name}: {python_type}  # {agents_str} - {description}')
            else:
                lines.append(f'{var_name}: {python_type}  # {agents_str}')

        return lines

    def _generate_pydantic_model(self, schema: Dict[str, Any], class_name: str) -> str:
        """Generate a Pydantic model class from JSON Schema."""
        lines = [f'class {class_name}(BaseModel):']
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))

        if not properties:
            lines.append('    pass')
            return '\n'.join(lines)

        for prop_name, prop_schema in properties.items():
            prop_type = normalize_json_type(prop_schema.get("type", "string"))
            python_type = JSON_TO_PYDANTIC_TYPE.get(prop_type, "Any")
            description = prop_schema.get("description", "")
            default = prop_schema.get("default")

            if prop_name not in required:
                python_type = f"Optional[{python_type}]"
                if default is None:
                    default = "None"

            field_args = []
            if description:
                field_args.append(f'description="{escape_string(description)}"')

            if default is not None and default != "None":
                field_args.append(f'default={repr(default)}')
            elif prop_name not in required:
                field_args.append('default=None')

            if field_args:
                lines.append(f'    {prop_name}: {python_type} = Field({", ".join(field_args)})')
            else:
                lines.append(f'    {prop_name}: {python_type}')

        return '\n'.join(lines)

    def _schema_to_params(self, schema: Dict[str, Any]) -> str:
        """Convert JSON Schema to function parameters.

        Python requires positional params (no default) before keyword params (with default).
        """
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))

        required_params = []
        optional_params = []

        for prop_name, prop_schema in properties.items():
            prop_type = normalize_json_type(prop_schema.get("type", "string"))
            python_type = JSON_TO_PYTHON_TYPE.get(prop_type, "Any")

            if prop_name in required:
                required_params.append(f'{prop_name}: {python_type}')
            else:
                # Get default from schema (None if not specified)
                # repr(None) -> 'None' (Python keyword), not "'None'" (string literal)
                default = prop_schema.get("default")
                optional_params.append(f'{prop_name}: {python_type} = {repr(default)}')

        # Required params must come before optional params
        return ', '.join(required_params + optional_params)
