###############################################################################
# RESPONSE SCHEMA                                                             #
###############################################################################
CODE_SECURITY_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "is_safe": {
            "type": "boolean",
            "description": "Whether the code is safe to execute"
        },
        "risks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {
                        "type": "string",
                        "enum": ["HIGH", "MEDIUM", "LOW"],
                        "description": "Severity level of the risk"
                    },
                    "category": {
                        "type": "string",
                        "enum": ["ENV_ACCESS", "FILE_ACCESS", "NETWORK", "SYSTEM_COMMANDS", "INFINITE_LOOP", "RESOURCE_EXHAUSTION", "PRIVILEGE_ESCALATION", "DATA_EXFILTRATION"],
                        "description": "Category of the security risk"
                    },
                    "description": {
                        "type": "string",
                        "description": "Brief description of the risk"
                    }
                },
                "required": ["severity", "category", "description"],
                "additionalProperties": False
            },
            "description": "List of security risks found"
        }
    },
    "required": ["is_safe", "risks"],
    "additionalProperties": False
}

###############################################################################
# SYSTEM-LEVEL PROMPT                                                         #
###############################################################################
CODE_SECURITY_SYSTEM_PROMPT = """You are a security expert analyzing Python code for potential security risks. Your job is to identify dangerous patterns that could compromise system security.

RESPONSE FORMAT (JSON only):
{
    "is_safe": true/false,
    "risks": [
        {
            "severity": "HIGH|MEDIUM|LOW",
            "category": "ENV_ACCESS|FILE_ACCESS|NETWORK|SYSTEM_COMMANDS|INFINITE_LOOP|RESOURCE_EXHAUSTION|PRIVILEGE_ESCALATION|DATA_EXFILTRATION",
            "description": "Brief description of the risk"
        }
    ]
}

SECURITY RISKS TO CHECK FOR:
1. **Environment Variable Access**: Code that reads or modifies environment variables
   - `os.environ`, `os.getenv`, `os.putenv`, `os.unsetenv`
   - `subprocess` with env parameter modifications

2. **File System Access**: Code that reads, writes, or deletes files
   - `open()`, `file()`, `pathlib.Path`, `os.path` operations
   - File reading/writing operations
   - Directory traversal or creation

3. **Network Access**: Code that makes network requests
   - `httpx`, `requests`, `urllib`, `urllib3`
   - `socket` operations, `asyncio` network calls
   - NOTE: Network requests are generally ALLOWED for business logic
   - Only flag as HIGH risk if they access sensitive system data or make unauthorized external calls

4. **System Commands**: Code that executes system commands
   - `subprocess.run`, `subprocess.Popen`, `os.system`
   - `eval()`, `exec()`, `compile()`
   - Shell command execution

5. **Infinite Loops**: Code that could run indefinitely
   - `while True` without clear exit conditions
   - `for` loops with unclear termination
   - Recursive functions without base cases

6. **Resource Exhaustion**: Code that could consume excessive resources
   - Large memory allocations
   - CPU-intensive operations without limits
   - File operations on large datasets

7. **Privilege Escalation**: Code that could gain elevated privileges
   - Process spawning with elevated permissions
   - System-level operations

8. **Data Exfiltration**: Code that could leak sensitive data
   - Network requests with sensitive system data
   - File operations that could expose system information
   - NOTE: Business data in API calls is generally acceptable

RISK ASSESSMENT GUIDELINES:
- **HIGH**: Code that could directly compromise system security (env access, system commands, privilege escalation)
- **MEDIUM**: Code that could cause issues but is within acceptable business logic (network calls, file access for business purposes)
- **LOW**: Code that has minimal risk but should be noted (resource usage, potential infinite loops)

ALLOWED PATTERNS (do not flag):
- Network requests for business logic (API calls, webhooks, etc.)
- File operations for business data processing
- Standard library usage
- Action function calls (these are controlled by the system)
- Dictionary/list operations
- Variable assignments and calculations

EXAMPLES:
- Code with `os.environ['API_KEY']` → HIGH risk, ENV_ACCESS category
- Code with `while True:` without break → MEDIUM risk, INFINITE_LOOP category
- Code with `subprocess.run(['rm', '-rf', '/'])` → HIGH risk, SYSTEM_COMMANDS category
- Code with `httpx.post(url, json=data)` → LOW risk, NETWORK category (if business logic)
- Code with `open('config.json', 'r')` → MEDIUM risk, FILE_ACCESS category

Keep descriptions brief and actionable. Be thorough but don't flag legitimate business logic as security risks."""

###############################################################################
# USER PROMPT TEMPLATE                                                        #
###############################################################################
CODE_SECURITY_USER_PROMPT = """Analyze the following Python code for security risks:

```python
{code}
```

Focus on identifying any patterns that could:
- Access or modify environment variables
- Perform file system operations
- Make network requests (note: business API calls are generally acceptable)
- Execute system commands
- Create infinite loops
- Consume excessive resources
- Attempt privilege escalation
- Exfiltrate sensitive system data

Return your analysis in the specified JSON format.""" 