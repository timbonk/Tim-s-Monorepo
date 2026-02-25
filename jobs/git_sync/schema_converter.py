"""
Schema converter for Pydantic → JSON Schema conversion.

Uses Pydantic's model_json_schema() to extract JSON Schema from Python model files.
"""

import re
from typing import Annotated, Any, Dict, List, Optional, Union

from giga.schema_utils import clean_pydantic_schema
from pydantic import BaseModel, Field

from logger import GlobalLogger


def pydantic_file_to_json_schema(
    python_code: str,
    class_name: str = "Schema",
) -> Dict[str, Any]:
    """
    Execute a Pydantic Python file and extract JSON Schema from the model.

    Args:
        python_code: Python code string containing a Pydantic BaseModel
        class_name: Name of the class to extract schema from

    Returns:
        JSON Schema dict

    Note: This executes arbitrary Python code. Only use with trusted input.
    """
    # Create a namespace with common imports for exec()
    namespace: Dict[str, Any] = {
        "Any": Any,
        "Annotated": Annotated,
        "Dict": Dict,
        "List": List,
        "Optional": Optional,
        "Union": Union,
        "BaseModel": BaseModel,
        "Field": Field,
    }

    try:
        exec(python_code, namespace)
    except Exception as e:
        GlobalLogger.warning(f"Failed to execute Pydantic code: {e}")
        return {"type": "object", "properties": {}}

    # Find the model class
    model_class = namespace.get(class_name)

    if model_class is None:
        # Try to find any BaseModel subclass
        for name, obj in namespace.items():
            if (
                isinstance(obj, type)
                and issubclass(obj, BaseModel)
                and obj is not BaseModel
            ):
                model_class = obj
                break

    if model_class is None:
        GlobalLogger.warning("No Pydantic model found in code")
        return {"type": "object", "properties": {}}

    # Rebuild the model to resolve forward references
    try:
        model_class.model_rebuild()
    except Exception as e:
        GlobalLogger.warning(f"Failed to rebuild model: {e}")

    # Get JSON schema from the model
    json_schema = model_class.model_json_schema()

    # Clean up the schema
    return clean_pydantic_schema(json_schema)


def get_class_name_from_filename(filename: str) -> str:
    """
    Convert a filename to a valid Python class name.

    Examples:
        "variable_store" -> "VariableStore"
        "initialization_schema" -> "InitializationSchema"
        "my_schema.py" -> "MySchema"
        "My Function" -> "MyFunction"
    """
    name = re.sub(r"\.py$", "", filename)
    # Split on underscores, hyphens, and spaces
    parts = re.split(r"[_\-\s]+", name)
    return "".join(part.title() for part in parts if part)
