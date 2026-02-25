"""
Code Generation Utilities for Git Serializers.

Shared utilities for generating Python code from JSON schemas and data structures.
Used by multiple serializers for consistent code generation.
"""

import keyword
import re
from typing import Any, Dict, List, Tuple

# =============================================================================
# Type Mappings
# =============================================================================

# JSON Schema type -> Python type (for type annotations)
JSON_TO_PYTHON_TYPE = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "array": "list",
    "object": "dict",
}

# JSON Schema type -> Pydantic type (uses typing.List for compatibility)
JSON_TO_PYDANTIC_TYPE = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "array": "List",
    "object": "dict",
}


# =============================================================================
# Type Normalization
# =============================================================================


def normalize_json_type(prop_type: Any, return_nullable: bool = False) -> str | Tuple[str, bool]:
    """
    Normalize JSON Schema type, handling nullable arrays like ["string", "null"].

    Args:
        prop_type: JSON Schema type (string or list like ["string", "null"])
        return_nullable: If True, return (type, is_nullable) tuple

    Returns:
        If return_nullable=False: normalized type string
        If return_nullable=True: tuple of (normalized_type, is_nullable)
    """
    if isinstance(prop_type, list):
        non_null_types = [t for t in prop_type if t != "null"]
        has_null = "null" in prop_type
        normalized = non_null_types[0] if non_null_types else "string"
        return (normalized, has_null) if return_nullable else normalized
    return (prop_type, False) if return_nullable else prop_type


# =============================================================================
# String Utilities
# =============================================================================


def escape_string(s: str) -> str:
    """Escape string for use in Python code (inside double quotes)."""
    if not s:
        return ""
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def to_class_name(name: str) -> str:
    """Convert a snake_case or kebab-case name to PascalCase class name."""
    parts = re.split(r'[_\-\s]+', name)
    return ''.join(part.title() for part in parts if part)


def sanitize_python_identifier(name: str) -> str:
    """
    Sanitize a name to be a valid Python identifier.

    - Replaces non-alphanumeric characters with underscores
    - Prepends underscore if starts with a digit
    """
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', name)
    if sanitized and sanitized[0].isdigit():
        sanitized = f"_{sanitized}"
    return sanitized


def is_valid_python_identifier(name: str) -> bool:
    """Check if a name is a valid Python identifier (and not a keyword)."""
    return name.isidentifier() and not keyword.iskeyword(name)


# =============================================================================
# Schema Conversion
# =============================================================================


def schema_to_python_type(prop_schema: dict) -> str:
    """Convert a JSON Schema property to Python type string."""
    prop_type = prop_schema.get("type", "string")
    normalized = normalize_json_type(prop_type)
    return JSON_TO_PYTHON_TYPE.get(normalized, "Any")


def schema_to_pydantic_type(prop_schema: dict) -> str:
    """Convert a JSON Schema property to Pydantic type string."""
    prop_type = prop_schema.get("type", "string")
    normalized = normalize_json_type(prop_type)
    return JSON_TO_PYDANTIC_TYPE.get(normalized, "Any")


# =============================================================================
# Pydantic Model Generation
# =============================================================================


def schema_to_params(schema: Dict[str, Any]) -> str:
    """
    Convert JSON schema to function parameters.

    Handles:
    - Type arrays like ["string", "null"] -> extracts first non-null type
    - Proper ordering: required params before optional params

    Returns:
        String like "name: str, count: int = None"
    """
    required_params = []
    optional_params = []
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))

    for name, prop in properties.items():
        prop_type = normalize_json_type(prop.get("type", "string"))
        py_type = JSON_TO_PYTHON_TYPE.get(prop_type, "Any")

        if name in required:
            required_params.append(f"{name}: {py_type}")
        else:
            optional_params.append(f"{name}: {py_type} = None")

    return ", ".join(required_params + optional_params)


def generate_variable_annotations(schema: Dict[str, Any]) -> List[str]:
    """Generate module-level variable annotations from JSON schema."""
    lines = []
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))

    for prop_name, prop_schema in properties.items():
        prop_type = normalize_json_type(prop_schema.get("type", "string"))
        python_type = JSON_TO_PYTHON_TYPE.get(prop_type, "Any")

        if prop_name not in required:
            python_type = f"Optional[{python_type}]"

        description = prop_schema.get("description", "")
        if description:
            lines.append(f'{prop_name}: {python_type}  # {description}')
        else:
            lines.append(f'{prop_name}: {python_type}')

    return lines


def generate_pydantic_class(schema: Dict[str, Any], class_name: str, docstring: str = None) -> str:
    """
    Generate a Pydantic BaseModel class from JSON schema.

    More sophisticated than generate_pydantic_model - handles:
    - Enum types as Literal[]
    - Optional docstrings
    - Full Field() with description, default, etc.
    """
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))

    lines = [f"class {class_name}(BaseModel):"]

    if docstring:
        lines.append(f'    """{docstring}"""')

    if not properties:
        lines.append('    pass')
        return '\n'.join(lines)

    for prop_name, prop_def in properties.items():
        field_line = _schema_property_to_pydantic_field(prop_name, prop_def, prop_name in required)
        lines.append(f'    {field_line}')

    return '\n'.join(lines)


def _schema_property_to_pydantic_field(name: str, prop: Dict[str, Any], is_required: bool) -> str:
    """Convert a JSON Schema property to a Pydantic field declaration."""
    prop_type, has_null = normalize_json_type(prop.get("type", "string"), return_nullable=True)
    py_type = JSON_TO_PYDANTIC_TYPE.get(prop_type, "str")

    # Handle enums
    if "enum" in prop:
        enum_values = prop["enum"]
        py_type = f'Literal[{", ".join(repr(v) for v in enum_values)}]'

    # Handle Optional
    if has_null or not is_required:
        py_type = f'Optional[{py_type}]'

    # Build Field() arguments
    field_args = []
    description = prop.get("description")
    if description:
        field_args.append(f'description="{escape_string(description)}"')

    default = prop.get("default")
    if default is not None:
        if isinstance(default, str):
            field_args.append(f'default="{escape_string(default)}"')
        else:
            field_args.append(f'default={repr(default)}')
    elif not is_required:
        field_args.append('default=None')

    if field_args:
        return f'{name}: {py_type} = Field({", ".join(field_args)})'
    return f'{name}: {py_type}'


def generate_pydantic_model(schema: Dict[str, Any], class_name: str) -> str:
    """
    Generate a Pydantic model class from JSON Schema.

    Args:
        schema: JSON Schema dict with properties, required, etc.
        class_name: Name for the generated class

    Returns:
        Python code string for the Pydantic model
    """
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))

    if not properties:
        return f"class {class_name}(BaseModel):\n    pass"

    lines = [f"class {class_name}(BaseModel):"]

    for prop_name, prop_schema in properties.items():
        prop_type = normalize_json_type(prop_schema.get("type", "string"))
        python_type = JSON_TO_PYDANTIC_TYPE.get(prop_type, "Any")

        has_default = "default" in prop_schema
        default_value = prop_schema.get("default")

        # Make optional if not required or has a default
        if prop_name not in required or has_default:
            python_type = f"Optional[{python_type}]"
            if has_default:
                if default_value is None:
                    default_val = "None"
                elif isinstance(default_value, str):
                    default_val = f'"{escape_string(default_value)}"'
                elif isinstance(default_value, bool):
                    default_val = str(default_value)
                else:
                    default_val = repr(default_value)
            else:
                default_val = "None"
        else:
            default_val = None

        # Add description as Field if present
        prop_desc = prop_schema.get("description", "")
        if prop_desc:
            field_default = f"default={default_val}" if default_val else "..."
            lines.append(f'    {prop_name}: {python_type} = Field({field_default}, description="{escape_string(prop_desc)}")')
        else:
            if default_val is not None:
                lines.append(f"    {prop_name}: {python_type} = {default_val}")
            else:
                lines.append(f"    {prop_name}: {python_type}")

    return "\n".join(lines)
