###############################################################################
# RESPONSE SCHEMA                                                             #
###############################################################################
CODE_VERIFICATION_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "valid": {
            "type": "boolean",
            "description": "Whether the code is valid"
        },
        "error": {
            "type": "string",
            "description": "Error message if the code is invalid"
        }
    },
    "required": ["valid", "error"],
    "additionalProperties": False
}

###############################################################################
# SYSTEM-LEVEL PROMPT                                                         #
###############################################################################
CODE_VERIFICATION_SYSTEM_PROMPT = """You are a Python code validator for both syntax and semantic correctness.

Your job is to validate Python code for syntax errors and semantic correctness, focusing on code-type-specific requirements.

RESPONSE FORMAT (JSON only):
{
    "valid": true/false,
    "error": "specific error description if valid is false, otherwise null"
}

ERROR MESSAGE STANDARDS:
- Be specific: "Missing colon after 'if' statement" not "Syntax error"
- Be actionable: "Define 'user_input' variable before using it" not "Undefined variable"
- Be concise: Keep under 100 characters when possible
- Use consistent terms: "return statement", "variable", "function", etc.

GENERAL VALIDATION RULES:
- The code provided includes all necessary context, imports, and function definitions
- Treat the code as a complete, runnable Python script
- Ignore comments (lines starting with #) for validation
- Ignore empty lines for validation
- BE CONSERVATIVE - only flag clear errors
- If unsure, respond with "valid": true
- Action functions are MOCK functions for validation purposes
- Do NOT validate action function return values or assume specific return structures
- Focus on code structure, syntax, and variable usage, not action implementation details

VALIDATE FOR:
- Syntax errors (missing colons, indentation issues, etc.)
- Allow variable annotations like x: bool = True
- Variable usage (undefined variables that would cause NameError)
- Code-type-specific requirements (detailed in user prompt)

DO NOT FLAG:
- Stylistic issues
- Performance concerns
- Best practice violations
- Variables that might be defined dynamically at runtime
- Action function return value structures (they are mocks)
- Missing keys in action function return dictionaries (assume they exist for validation)
- CRITICAL: Any dictionary access like result['key'] or variable['key'] - assume keys exist
- Potential KeyError, IndexError, or TypeError from dictionary/list access
- Assert statements - assume variables in assert statements are defined
- Variables used in assert statements - they are typically defined before the assert"""

###############################################################################
# PROMPT BUILDERS                                                             #
###############################################################################
def build_executable_code_prompt(
    code: str,
    code_name: str,
    global_vars_schema: dict | None = None,
    input_schema: dict | None = None,
) -> str:
    """
    Construct the verification prompt for an EXECUTABLE code block.
    """
    # Extract available variables from schema
    available_vars = []
    if global_vars_schema and global_vars_schema.get('properties'):
        available_vars = list(global_vars_schema['properties'].keys())
    
    # Extract input parameters from input schema
    input_params = []
    if input_schema and input_schema.get('properties'):
        input_params = list(input_schema['properties'].keys())
    
    base_prompt = f"""VALIDATE: EXECUTABLE CODE BLOCK - {code_name}

IMPORTANT: The following variables are ALWAYS available and should NOT be flagged as undefined:
GLOBAL VARIABLES:
{chr(10).join(f"   - {var}" for var in available_vars) if available_vars else "   - None"}
INPUT PARAMETERS:
{chr(10).join(f"   - {var}" for var in input_params) if input_params else "   - None"}

The following code includes all necessary context, imports, and function definitions:

```python
{code}
```

REQUIREMENTS:
1. ALL code paths must return a dictionary with exactly these keys:
   - "store_updates" (the key name must be exactly this)
   - "assistant_message" (the key name must be exactly this)

2. The values assigned to these keys can be any defined variables:
   - store_updates can be any defined variable (e.g., store_updates, dict(), {{}}, etc.)
   - assistant_message can be any defined variable (e.g., assistant_message, assistant_msg_success, assistant_msg_fail, alcohol_message, etc.)

3. Any variables used in the return statement must be defined before the return or in the input parameters or in the global variables.

4. Any other variables used in the code must be either:
   - Defined in this code block
   - Available from global variables: {available_vars}
   - Available from input parameters: {input_params}
   - Standard library imports/functions
   - Action functions (which are MOCK functions for validation)

5. ALL conditional branches (if/elif/else) must return the required dictionary structure

6. No code paths should return None, empty returns, or non-dictionary values

IMPORTANT NOTES:
- Action functions are MOCK functions provided for validation
- Do NOT validate action function return values or assume specific return structures
- Assume action functions return dictionaries with any keys that the code tries to access
- Focus on code structure, syntax, and variable usage, not action implementation details
- Variable names in return statements can be different (e.g., assistant_msg_success instead of assistant_message)
- Only check that required keys exist in return dictionary, not specific variable names
- The dictionary keys must be exactly "store_updates" and "assistant_message"
- The values can be any defined variables
- CRITICAL: Do NOT flag potential KeyError for dictionary access - assume keys exist for validation
- CRITICAL: When code accesses result['key'] or variable['key'], assume the key exists - do NOT flag as KeyError
- CRITICAL: Dictionary access like result['output'] or variable['key'] is always valid for validation purposes
- CRITICAL: Assert statements are valid and variables in assert statements are assumed to be defined
- CRITICAL: Do NOT flag variables used in assert statements as undefined - they are typically defined before the assert

CHECK FOR:
- Undefined variables that would cause NameError
- Missing or incorrect return structure in any code path
- Unreachable return statement
- Code paths that don't return the required dictionary
- Missing return statements in conditional branches

VALIDATE and respond with {{"valid": true, "error": null}} if correct,
or specify the exact issue."""

    return base_prompt

def build_general_code_prompt(
    code: str,
    code_name: str,
    code_type: str = "initialization",
) -> str:
    """
    Construct the verification prompt for INITIALIZATION or POST-CONVERSATION code.
    """
    if code_type not in {"initialization", "post_conversation"}:
        raise ValueError("code_type must be 'initialization' or 'post_conversation'")

    context_vars = {
        "initialization": [
            "initialization_values (dict) - this variable is ALWAYS available as a parameter"
        ],
        "post_conversation": [
            "store_updates (dict) - this variable is ALWAYS available as a parameter",
            "analysis (dict) - analysis data from the conversation",
            "resolution_result (dict or None) - resolution result data if available",
            "tags (list) - list of tag values from the conversation",
            "custom_fields (list) - list of custom field data (excluding examples, options, description)",
            "events (list) - list of redacted event data",
            "call_data (dict) - call data information"
        ]
    }
    
    # Define return requirements for each code type
    return_requirements = {
        "initialization": "ALL code paths must return a dictionary (if any return statements exist)",
        "post_conversation": "Code must exit cleanly. At least one return path is required if return is used. However, it is valid to end execution via raise, early return in conditionals, or error-handling blocks like try/except. Not all branches need to return explicitly."
    }

    # Add executable code block access info for initialization
    executable_block_info = ""
    if code_type == "initialization":
        executable_block_info = """
EXECUTABLE CODE BLOCK ACCESS:
- All executable code blocks are available as async function calls
- You can call other executable code blocks by their names (e.g., await some_code_block())
- These functions are MOCK functions for validation - do NOT validate their return structures"""

    return f"""VALIDATE: {code_type.upper()} CODE - {code_name}

The following code includes all necessary context, imports, and function definitions:

```python
{code}
```

CODE REQUIREMENTS:
1. {return_requirements[code_type]}

AVAILABLE VARIABLES:
{chr(10).join(f"- {var}" for var in context_vars[code_type])}
- Any variables defined within this code block
- Standard library imports/functions{executable_block_info}

IMPORTANT VALIDATION RULES:
- All variables listed above are available in the code block's scope
- Assert statements are valid and should NOT be flagged as errors
- Variables used in assert statements are assumed to be defined (they are typically defined before the assert)
- RUNTIME ISSUES ARE NOT VALIDATION ERRORS:
  - Do NOT flag dictionary access like result['key'] or variable['key']
  - Do NOT flag potential KeyError, IndexError, or TypeError
  - These are runtime issues, not validation errors

VALIDATE and respond with {{"valid": true, "error": null}} if correct,
or specify the exact issue.""" 