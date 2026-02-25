"""
Constants for git sync serializers.

Centralizes magic strings, paths, and configuration values.
"""

# =============================================================================
# Entity Kinds (K8s-style resource types)
# =============================================================================

ENTITY_KINDS = {
    "agent",
    "shared_policy",
    "shared_code",
    "test_case",
}

# =============================================================================
# Directory Structure
# =============================================================================

# Top-level directories
SHARED_DIR = "shared"
AGENTS_DIR = "agents"

# Subdirectories under shared/
POLICIES_SUBDIR = "policies"
CODE_SUBDIR = "code"
TEST_CASES_SUBDIR = "test_cases"
ACTIONS_FILE = "actions.py"

# Agent directory structure
AGENT_YAML = "agent.yaml"
AGENT_PY = "agent.py"
APIS_PY = "apis.py"
SCHEMAS_FILE = "schemas.py"
POLICIES_DIR = "policies"

# Shared code structure
INIT_PY = "__init__.py"
INPUT_SCHEMA_PY = "input_schema.py"

# =============================================================================
# Standard Policy Names
# =============================================================================

STANDARD_POLICIES = ["rules", "brand", "general", "overrides"]
DOCS_DIR = "docs"
SCENARIOS_DIR = "scenarios"

# =============================================================================
# YAML Files to Skip During Scanning
# =============================================================================

SKIP_YAML_FILES = {
    ".pre-commit-config.yaml",
    "docker-compose.yaml",
    "docker-compose.yml",
}

# Directories to skip
SKIP_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    "venv",
    ".venv",
    "giga",  # SDK directory
}

# =============================================================================
# Default Values
# =============================================================================

DEFAULT_AGENT_TYPE = "CHAT"
DEFAULT_VERSION = 1.0
DEFAULT_POLICY_TYPE = "rules"
DEFAULT_CODE_KIND = "executable_block"

# Test case defaults
DEFAULT_MAX_STEPS = 20
DEFAULT_SIMULATIONS_PER_RUN = 3
