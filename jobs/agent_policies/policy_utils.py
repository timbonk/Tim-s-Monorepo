from typing import Any, Dict, List


def extract_top_level_variable_names(json_schema: Dict[str, Any]) -> List[str]:
    """
    Extracts the top-level variable names from a valid JSON schema.
    """
    # Check if schema has properties field (standard in JSON Schema)
    if "properties" in json_schema:
        return list(json_schema["properties"].keys())
    
    # For schemas that might be directly using property names at top level
    return list(json_schema.keys()) 