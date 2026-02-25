"""
Filesystem exporter for git sync - converts JSON data from giga_support to YAML/JSON files.

This module provides the public interface for exporting team data to the filesystem.
The actual implementation is delegated to serializers (git_sync/serializers/).

Functions exported:
- export_team_to_filesystem: Main entry point for exporting team data
- BlockNoteConversion: Data class for BlockNote → Markdown conversion
- add_export_error: Helper for adding errors to export summary
- _batch_dump_blocknotes_as_markdown: Batch convert BlockNote to Markdown
- _write_gitignore: Write .gitignore file
- _write_agents_md: Write AGENTS.md documentation
- _write_requirements_txt: Write requirements.txt with SDK dependency
- _write_python_version: Write .python-version file
- _write_giga_config: Write giga.config.json with service URLs
- _remove_legacy_giga_sdk: Remove old bundled SDK directory (backward compatibility)
"""

import shutil
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, ConfigDict

from logger import GlobalLogger
from node_utils.blocknote import blocks_to_markdown

# =============================================================================
# Data Classes
# =============================================================================


class BlockNoteConversion(BaseModel):
    """A BlockNote document to be converted to Markdown."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    data: Dict[str, Any] | List[Any] | None
    output_path: Path
    frontmatter: Dict[str, Any] | None = None
    legacy_files: List[Path] | None = None  # Files to delete after successful write


class BlockNoteConversionError(Exception):
    """Raised when BlockNote to Markdown conversion fails."""
    pass


# =============================================================================
# Public Functions
# =============================================================================


def add_export_error(
    summary: Dict[str, Any],
    error_type: str,
    error: Exception,
    item_id: Optional[str] = None,
    item_name: Optional[str] = None,
    include_traceback: bool = True,
) -> None:
    """
    Add an error to the export summary with consistent format.

    Args:
        summary: Summary dict to append error to
        error_type: Type of entity that failed (e.g., "agent", "shared_code")
        error: The exception that occurred
        item_id: Optional ID of the failed item
        item_name: Optional name of the failed item
        include_traceback: Whether to include traceback in error
    """
    error_entry: Dict[str, Any] = {
        "type": error_type,
        "error": str(error),
    }
    if item_id:
        error_entry["id"] = item_id
    if item_name:
        error_entry["name"] = item_name
    if include_traceback:
        error_entry["traceback"] = traceback.format_exc()

    summary["errors"].append(error_entry)


def export_team_to_filesystem(
    export_data: Dict[str, Any],
    output_dir: Path,
) -> Dict[str, Any]:
    """
    Convert export data from giga_support to filesystem structure.

    This is a thin wrapper around RepoSerializer.write_all() for backwards
    compatibility. The actual implementation has been moved to the serializers.

    Args:
        export_data: Data from giga_support.get_team_export_data()
        output_dir: Directory to write files to

    Returns:
        Summary dict with counts and any errors
    """
    from git_sync.serializers import RepoSerializer

    serializer = RepoSerializer(output_dir)
    return serializer.write_all(export_data, output_dir)


# =============================================================================
# File Utilities
# =============================================================================


def _remove_legacy_giga_sdk(output_dir: Path) -> None:
    """Remove old bundled giga/ SDK directory for backward compatibility.
    
    Previously synced repos have a giga/ directory containing the bundled SDK.
    The new system uses an external giga-sdk package via requirements.txt.
    We must remove the old directory to prevent Python from importing the
    outdated local copy instead of the installed package.
    """
    giga_dir = output_dir / "giga"
    if giga_dir.exists() and giga_dir.is_dir():
        GlobalLogger.info(f"Removing legacy giga/ SDK directory from {output_dir}")
        shutil.rmtree(giga_dir)


def _write_gitignore(output_dir: Path) -> None:
    """Write .gitignore file to exclude Python cache and other common files."""
    gitignore_content = """# Python bytecode and cache
__pycache__/
*.py[cod]
*$py.class
.Python

# Distribution / packaging
build/
dist/
eggs/
*.egg-info/
*.egg
.eggs/
wheels/
pip-wheel-metadata/
*.manifest
*.spec

# Virtual environments
.venv/
venv/
ENV/
env/

# uv
.uv/

# Testing and coverage
.pytest_cache/
.coverage
htmlcov/
coverage.xml
*.cover
.hypothesis/

# Type checking
.mypy_cache/
.pytype/

# IDE and editors
.idea/
.vscode/
*.swp
*.swo
*~

# OS files
.DS_Store
Thumbs.db
"""
    gitignore_path = output_dir / ".gitignore"
    # Always overwrite to ensure correct patterns
    gitignore_path.write_text(gitignore_content, encoding="utf-8")


def _write_requirements_txt(output_dir: Path) -> None:
    """Write requirements.txt with giga-sdk dependency.
    
    Note: Customer repos are configuration repositories, not installable packages.
    We use requirements.txt instead of pyproject.toml to avoid build system issues.
    Using requirements.txt allows: pip install -r requirements.txt or uv pip install -r requirements.txt
    """
    from shared.constants import GIGA_SDK_REPO, LATEST_SUPPORTED_GIGA_SDK_VERSION
    
    content = f"""# Agent configuration dependencies
# Install with: pip install -r requirements.txt
#          or: uv pip install -r requirements.txt

httpx>=0.28.1
pydantic>=2.0
giga-sdk @ git+{GIGA_SDK_REPO}@{LATEST_SUPPORTED_GIGA_SDK_VERSION}
"""
    
    requirements_path = output_dir / "requirements.txt"
    requirements_path.write_text(content.strip() + "\n", encoding="utf-8")


def _write_python_version(output_dir: Path) -> None:
    """Write .python-version file for uv and other version managers."""
    python_version_path = output_dir / ".python-version"
    python_version_path.write_text("3.12\n", encoding="utf-8")


def _write_giga_config(output_dir: Path, team_id: str, org_id: str) -> None:
    """Write giga.config.json with service base URLs based on ENV.

    This config file is read by the giga CLI to determine which endpoints
    to use for validate and other commands. The URLs are populated based
    on the current deployment environment (local/dev/prod).

    Prod exports intentionally skip this file until CLI rollout.
    """
    import json
    import os
    from datetime import datetime

    from shared.constants import MIN_SUPPORTED_SDK_VERSION
    from shared.utils.service_urls import (
        DEFAULT_ENV,
        ENV_PROD,
        get_auth_client_id,
        get_auth_url,
        get_giga_support_url,
        get_jobs_url,
    )

    env = os.getenv("ENV") or DEFAULT_ENV
    # TODO: Remove this hardcoded prod skip once CLI is released in prod
    # and we can always write giga.config.json for prod exports.
    if env == ENV_PROD:
        GlobalLogger.info(
            "Skipping giga.config.json for prod export "
            "(temporary until CLI is released in prod)."
        )
        return

    config = {
        "min_supported_sdk_version": MIN_SUPPORTED_SDK_VERSION,
        "environment": env,
        "team_id": team_id,
        "org_id": org_id,
        "services": {
            "jobs": {
                "base_url": get_jobs_url(env),
                "endpoints": {
                    "validate": "/validate"
                }
            },
            "giga_support": {
                "base_url": get_giga_support_url(env),
                "endpoints": {}
            }
        },
        "auth": {
            "auth_url": get_auth_url(env),
            "client_id": get_auth_client_id(env),
        },
        "generated_at": datetime.utcnow().isoformat() + "Z"
    }

    config_path = output_dir / "giga.config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def _format_frontmatter(frontmatter: Dict[str, Any] | None) -> str:
    """Render YAML frontmatter for Markdown files."""
    if not frontmatter:
        return ""
    yaml_text = yaml.safe_dump(
        frontmatter,
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
    ).strip()
    if not yaml_text:
        return ""
    return f"---\n{yaml_text}\n---\n\n"


# =============================================================================
# BlockNote Conversion
# =============================================================================


def _is_valid_blocknote(blocks: Any) -> bool:
    """Quick structural validation of BlockNote blocks.

    Catches obviously malformed data before sending to CLI.
    Does not guarantee CLI success but filters out common issues.
    """
    if not isinstance(blocks, list):
        return False
    for block in blocks:
        if not isinstance(block, dict) or "type" not in block:
            return False
    return True


def _batch_dump_blocknotes_as_markdown(conversions: List[BlockNoteConversion]) -> List[Dict[str, Any]]:
    """Convert multiple BlockNote documents to Markdown.

    Returns:
        List of error dicts for any failed conversions (empty list if all succeeded).
        Each error dict has 'path' and 'error' keys.
    """
    GlobalLogger.debug(f"_batch_dump_blocknotes_as_markdown called with {len(conversions)} conversions")
    errors = []

    if not conversions:
        return errors

    pending_blocks = []
    pending_paths = []
    pending_frontmatter = []
    pending_legacy_files = []

    for conversion in conversions:
        data = conversion.data
        path = conversion.output_path
        frontmatter = conversion.frontmatter
        legacy_files = conversion.legacy_files or []

        # Debug logging
        GlobalLogger.debug(f"Processing conversion for {path}")
        GlobalLogger.debug(f"Data type: {type(data)}")
        GlobalLogger.debug(f"Data keys: {data.keys() if isinstance(data, dict) else 'not a dict'}")

        # Extract blocks from data
        if not data:
            GlobalLogger.debug(f"Empty data, will write empty file to {path}")
            blocks = None
        elif isinstance(data, list):
            blocks = data or None
        elif isinstance(data, dict):
            blocks = data.get("blocks") or None
        else:
            # Unexpected type - track as error, don't write file
            error_msg = f"Unexpected BlockNote data type: expected dict or list, got {type(data).__name__}"
            GlobalLogger.warning(f"Invalid data type for {path}: {error_msg}")
            errors.append({"path": str(path), "error": error_msg})
            continue

        if blocks and _is_valid_blocknote(blocks):
            GlobalLogger.debug(f"Valid blocks ({len(blocks)} blocks) queued for {path}")
            pending_blocks.append(blocks)
            pending_paths.append(path)
            pending_frontmatter.append(frontmatter)
            pending_legacy_files.append(legacy_files)
        elif blocks:
            # Malformed blocks - track as error, don't write file
            GlobalLogger.warning(f"Invalid BlockNote data for {path}: blocks missing 'type' field")
            errors.append({"path": str(path), "error": "Invalid BlockNote data: blocks missing 'type' field"})
        else:
            # No blocks - write empty file
            GlobalLogger.debug(f"No blocks, writing empty file to {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            content = _format_frontmatter(frontmatter) if frontmatter else ""
            path.write_text(content, encoding="utf-8")
            # Delete legacy files after successful write
            for legacy_file in legacy_files:
                if legacy_file.exists():
                    legacy_file.unlink()

    if not pending_blocks:
        GlobalLogger.debug("No valid blocks to convert")
        return errors

    GlobalLogger.debug(f"Converting {len(pending_blocks)} documents to markdown in one batch")

    # Batch convert all documents at once (CLI has per-record error isolation)
    try:
        results = blocks_to_markdown(pending_blocks)
    except Exception as e:
        # Unexpected batch-level error - track errors, don't write files
        GlobalLogger.error(f"Batch conversion failed entirely: {e}")
        for path in pending_paths:
            errors.append({"path": str(path), "error": f"Batch conversion failed: {str(e)}"})
        return errors

    # Process results - CLI returns per-record errors as {error: "...", success: false}
    for result, path, frontmatter, legacy_files in zip(results, pending_paths, pending_frontmatter, pending_legacy_files):
        if isinstance(result, dict) and result.get("success") is False:
            # This conversion failed - track error, don't write file
            error_msg = result.get("error", "Unknown error")
            GlobalLogger.error(f"Failed to convert BlockNote for {path}: {error_msg}")
            errors.append({"path": str(path), "error": error_msg})
        else:
            # Successful conversion - write markdown (must be string)
            path.parent.mkdir(parents=True, exist_ok=True)
            content = result
            if frontmatter:
                content = f"{_format_frontmatter(frontmatter)}{result}"
            path.write_text(content, encoding="utf-8")
            GlobalLogger.debug(f"Wrote {len(result)} chars to {path}")
            # Delete legacy files after successful write
            for legacy_file in legacy_files:
                if legacy_file.exists():
                    legacy_file.unlink()

    return errors


# =============================================================================
# Documentation Generation
# =============================================================================


def _write_agents_md(output_dir: Path) -> None:
    """Write AGENTS.md documentation file to the output directory."""
    content = '''# Agent Configuration Guide

This repository contains agent configurations that sync with the GigaML platform.
Changes made here will be imported into the platform on push.

## Directory Structure

```
├── AGENTS.md                  # This documentation file
├── requirements.txt           # Python dependencies (includes giga-sdk)
├── .python-version            # Python version specification
├── agents/
│   └── {agent-git-name}/
│       ├── agent.yaml         # Agent configuration
│       ├── agent.py           # Code blocks and hooks
│       ├── schemas.py         # Pydantic schemas (variable store, code block inputs)
│       └── policies/          # Policy configurations (Markdown format)
│           ├── rules.md
│           ├── brand.md
│           ├── overrides.md
│           ├── docs/          # Supporting documents (Markdown)
│           └── scenarios/     # Conversation scenarios (Markdown)
└── shared/
    ├── actions.py             # Shared API action definitions
    ├── policies/
    │   └── {any-folders}/
    │       └── {policy-file}.md  # Markdown with YAML frontmatter
    └── code/
        └── {code-name}/
            └── __init__.py      # @code_block decorator + function
```

## Getting Started

### Installation

1. Ensure you have Python 3.12+ installed
2. Install dependencies:

```bash
pip install -r requirements.txt
```

Or using uv:

```bash
uv pip install -r requirements.txt
```

### SDK Version

This repository uses `giga-sdk` version specified in `requirements.txt`. The SDK version is automatically updated when you sync from the platform.

## Creating New Resources

### New Shared Policy

Create a new Markdown file anywhere under `shared/policies/`:

> **⚠️ IMPORTANT FOR NEW SHARED POLICIES:**
> - The policy **name** comes from the `name:` field in the frontmatter (NOT the file name)
> - The `git_name:` in frontmatter is required and must be unique within the team
> - Do NOT include `template_id` in frontmatter for new policies

**Example**: Create `shared/policies/restaurant/restaurant-sop.md` with:

**restaurant-sop.md**:
```markdown
---
name: "Restaurant Service Standards"  # ← This is the policy name shown in UI
git_name: "restaurant-sop"  # ← Used for git sync + agent references
description: "Customer service guidelines for restaurant agents"
policy_type: "SCENARIO"  # Options: SCENARIO, RULE, GENERAL
---

# Service Excellence

Always greet customers warmly and professionally.

Use {@customer_name} when available to personalize interactions.

When processing orders, use {confirmOrder()} to verify details.
```

**Key Points**:
- ✅ Policy name = value of `name:` in frontmatter
- ✅ git_name = stable identifier used for sync
- ✅ File location is flexible (nested folders allowed)

### New Shared Code Block

Create a new folder in `shared/code/{code-name}/` with:

> **⚠️ IMPORTANT FOR NEW SHARED CODE BLOCKS:**
> Do NOT include `template_id` in the @code_block decorator for new code blocks!
> It will be auto-generated when imported from git and pushed back to the repository.
> Only existing code blocks that have been previously imported should have this field.

**__init__.py** (all metadata in the @code_block decorator):
```python
from giga import code_block

@code_block(
    # template_id="",  # ⚠️ OMIT THIS FIELD for new code blocks - auto-generated on first import
    kind="executable_block",  # or "post_conversation"
    description="What this code block does",
)
async def my_code_block() -> dict:
    """
    Access variable store directly as module-level globals.
    Do NOT use a 'store' parameter.
    """
    # Access variables directly (e.g., user_id, cart_items)

    # Return store_updates to persist variable changes
    return {
        "store_updates": {"user_id": "new_value"},  # Updates to variable store
        "assistant_message": "Response to user"
    }
```

### New Shared Action

Create or add to `shared/actions.py` in the repository root:

> **⚠️ IMPORTANT:** Actions MUST be defined in `shared/actions.py`, NOT in agent.py files.

**shared/actions.py**:
```python
from giga import api

get_user = api(
    name="get_user",
    url="https://api.example.com/users/{user_id}",
    description="Fetch user information",
    method="GET",
)

create_ticket = api(
    name="create_ticket",
    url="https://api.example.com/tickets",
    description="Create a support ticket",
    method="POST",
    body={"title": "{title}", "description": "{description}"}
)
```

**Register in agent.py**:
```python
from shared.actions import get_user, create_ticket

agent.register_action(get_user, is_available_to_llm=True)
agent.register_action(create_ticket, is_available_to_llm=True)
```

### New Agent

Create a new folder in `agents/{agent-git-name}/` with the following files:

> **⚠️ IMPORTANT FOR NEW AGENTS:**
> `git_name` is required in agent.yaml and should match the folder name.

**agent.yaml**:
```yaml
# CORE CONFIGURATION (Required)
org_id: your-org-id  # Auto-populated on export, do not modify
name: "My Agent Name"  # Display name
git_name: "my-agent-name"  # Stable identifier for git sync
description: "What this agent does"
agent_type: MULTI_MODAL  # Options: CHAT, VOICE, MULTI_MODAL, REASONING
status: PUBLISHED  # Options: PUBLISHED, DRAFT
llm:
  model: gpt-4.1-priority  # LLM model to use
code: agent.py  # Path to code file
schemas: schemas.py  # Path to schemas file

# POLICIES (Required - create empty files if not used)
policies:
  rules: policies/rules.md
  brand: policies/brand.md
  overrides: policies/overrides.md
  docs_dir: null  # Optional: policies/docs/ for supporting documents (Markdown)
  scenarios_dir: null  # Optional: policies/scenarios/ for SOPs (Markdown)

# SHARED RESOURCES (Optional)
# shared_policies: Reference shared policies from shared/policies/
#   - "bakery-sop"  # References git_name in policy frontmatter
shared_policies: []
knowledge_base: []  # List of knowledge base IDs
boosted_words: []  # List of words to boost in transcription

# VOICE CONFIGURATION (Required for VOICE/MULTI_MODAL agents)
voice_config:
  language: en-US  # Options: en-US, en-GB, en-IN, multi, es-419, es, fr, zh, de, hi, ar, ja, pt-PT, pt-BR, ru, it, ko, nl, pl
  min_silence_duration: 0.4  # Seconds of silence before considering speech ended
  min_speech_duration_seconds: 0.2  # Minimum speech duration to process
  sensitivity_threshold: 0.7  # Voice activity detection sensitivity (0-1)
  should_transfer_using_sip_refer: false
  allow_keypad_input_tool: false  # Enable DTMF keypad input
  allow_send_sms_tool: false  # Enable SMS sending
  smart_eou: false  # Smart end-of-utterance detection
  dynamic_speed: false  # Adjust speech speed dynamically
  enable_hedged_llm_requests: false
  dynamic_language: false  # Auto-detect and switch languages

  # Transfer Configuration
  warm_transfer_config:
    enabled: false
    instructions: ''
    default_outbound_trunk_sid: ''

  # DTMF/Keypad Configuration
  dtmf_config:
    enabled: false
    delay_after_press_ms: 1000

  # Background Audio
  background_sound_config:
    sound: none  # Options: none, call_center, coffee_shop
    volume: 1  # 0-1

  # Transcription
  transcription_config:
    prompt: null  # Custom transcription prompt
    service: deepgram  # Options: deepgram, whisper
    smart_format: true
    zero_data_retention: false

  # Voicemail
  voicemail_config:
    enabled: false
    instructions: 'Send this message to the user: ...'

  # SMS Configuration
  sms_config:
    enabled: false
    send_if_answered: false
    send_if_unanswered: false
    send_on_call_start: false
    answered_sms_instructions: ''
    call_start_sms_instructions: ''
    unanswered_sms_instructions: ''

  # DWR (Did We Resolve) Configuration
  dwr_config:
    enabled: false
    traffic_percentage: 0  # 0-100
    sms:
      enabled: false
      template: ''
      phone_number: null
      reply_window_hours: 24
      traffic_percentage: 0
    csat:
      enabled: false
      question: 'On a scale of {scale_min} to {scale_max}...'
      scale_min: 1
      scale_max: 5
      feedback_enabled: false
      feedback_question: 'Why did you give {csat_score}?'
      feedback_threshold: 3

  # Call Duration
  call_duration_config:
    enabled: false
    max_duration_minutes: 60
    transfer_phone_number: ''
    transfer_on_max_duration: false

  # Hallucination Detection
  hallucination_detection_config:
    enabled: false
    correction_message: 'Actually, hold on. Let me correct that.'

# RAG CONFIGURATION (Optional)
rag_config:
  kb_configs: []
  final_doc_count: 0
  contextual_query: false
  rag_context_window: 15

# MCP (Model Context Protocol) CONFIGURATION (Optional)
mcp_config:
  enabled: false
  servers: []
  namespace_prefix: mcp

# IDENTITY CONFIGURATION (Required)
identity_config:
  strategy: random  # Options: random, round_robin, weighted
  identities:
  - gender: female  # Options: male, female
    timezone: America/New_York
    agent_name: Assistant
    voice_model: null  # Optional override. Keep null/omit to use provider defaults.
    voice_settings:
      voice_id: voice-id-here  # Voice provider's voice ID
      voice_name: Voice Name  # Display name
      voice_speed: 0.9  # 0.5-2.0
      voice_provider: elevenlabs  # Options: elevenlabs, cartesia, openai
  probabilities:
    '0': 1  # Weight for each identity (index: weight)

# WELCOME MESSAGE (Optional)
# Two modes available (only applies when initial_speaker: AI_FIRST):
#   1. Static messages (use_variation: false) - requires at least one welcome_messages entry
#   2. Smart variation (use_variation: true) - requires non-empty instructions, welcome_messages can be empty
# Variables: Use {variable_name} syntax (e.g., "Hello {customer_name}!")
#   Note: This differs from policies which use {@variable_name} - welcome messages use simple braces.
welcome_message_config:
  instructions: ''  # Required when use_variation is true - LLM generates welcome from this
  delay_seconds: 0
  use_variation: false  # Set to true to use AI-generated welcome messages from instructions
  welcome_messages:  # Required when use_variation is false
  - text: 'Hello! How can I help you today?'
    delay: 0

# INACTIVITY HANDLING (Optional)
# Variables in sample_messages use {variable_name} syntax (same as welcome messages).
inactivity_config:
  enabled: true
  min_timeout: 15  # Seconds
  max_timeout: 120  # Seconds
  close_at_end: true  # End conversation after final timeout
  steps:
  - sample_messages:
    - 'Are you still there?'
  - sample_messages:
    - 'I\\'m here whenever you\\'re ready.'
  initial:
    enabled: true
    timeout: 10
    close_at_end: false
    steps:
    - sample_messages:
      - 'Sorry, I may not be able to hear you. Can you speak louder?'

# REPEAT SESSION (Optional)
repeat_session_config:
  enabled: false
  fields_to_match:
  - from_number  # Match on phone number
  lookback_minutes: 30

# GUARDRAILS (Optional)
guardrails: []  # List of guardrail configurations

# HUMAN TRANSFER (Optional)
human_transfer_config:
  enabled: false
  instructions: 'Transfer when...'
  enable_ivr_input: false
  transfer_reasons:
  - name: technical_issue  # Internal tag: letters, numbers, spaces, underscores only
    description: When customer needs technical help  # Allowed: letters, numbers, spaces, _,.-:()[]'!?
    phone_number: '+15551234567'  # E.164 format
  transfer_summary_instructions: 'Provide a summary of...'

# CLOSE TICKET (Optional)
close_ticket_config:
  enabled: false
  instructions: ''
  close_reasons:
  - name: issue_resolved  # Internal tag: letters, numbers, spaces, underscores only
    description: Customers issue was resolved  # ⚠️ NO special characters except underscore!

# ADVANCED SETTINGS
min_delay_after_user: 0  # Milliseconds
min_delay_after_agent: 0  # Milliseconds
initial_speaker: AI_FIRST  # Options: AI_FIRST, HUMAN_FIRST, STATIC
use_sandbox_executor: false
computer_use: false
max_tool_calls: 2  # Max tool calls per turn
client_side_tool_calls: []

# RECORDING & ANALYSIS
recording_config:
  redact_pii: false
  record_audio: true
  save_chat_history: true

session_analysis_config:
  resolution_statuses:
    resolved: 'User issue was satisfactorily addressed.'
    abandoned: 'Issue not resolved, conversation ended.'
    not_applicable: 'No issue needing resolution.'
  sentiment_categories:
    very_happy: 'User expresses satisfaction, gratitude.'
    happy: 'User satisfied, needs met.'
    neutral: 'No strong satisfaction or dissatisfaction.'
    unhappy: 'User frustrated or angry at agent.'
```

**agent.py**:
```python
from giga import Agent, CodeBlockResult
from typing import Optional

# Import schemas (source of truth for variable store and inputs)
from schemas import Variables

secrets: dict  # Team secrets - use secrets.get("KEY_NAME")

agent = Agent(name="My New Agent", config="agent.yaml", store=Variables)

# --- Variable Store ---
# Auto-generated annotations for IDE intellisense.
# Do not manually edit - update schemas.py instead.
# (exporter will regenerate these)
# --- End Variable Store ---

@agent.initialization
async def init(initialization_values: dict) -> dict:
    """Initialize conversation. No store parameter needed."""
    # Access/modify variables directly as module-level globals
    return {}

@agent.code_block(description="Example code block")
async def my_code_block() -> CodeBlockResult:
    """
    Code blocks access variables directly, NOT through store.
    Function signature is for intellisense - input_schema is source of truth.
    """
    return {
        "success": True,
        "assistant_message": "Hello!"
    }
```

**schemas.py**:
```python
from pydantic import BaseModel, Field
from typing import Optional

class Variables(BaseModel):
    """Global variables for this agent."""
    pass


class InitializationSchema(BaseModel):
    """Schema for initialization values passed to the agent (optional)."""
    pass


# Add input schemas for code blocks that need them:
# class MyCodeBlockInputSchema(BaseModel):
#     """Input schema for my_code_block."""
#     param1: str = Field(description="Description of param1")
```

> **⚠️ CRITICAL: Schema Consistency**
> Every schema class imported in `agent.py` MUST be defined in `schemas.py`.
> The exporter auto-generates imports for:
> - `Variables` (if variable store is used)
> - `InitializationSchema` (if initialization values are used)
> - `{CodeBlockName}InputSchema` (for each code block with an input schema)
>
> If you manually create schemas.py, ensure ALL these classes exist even if empty!

**policies/** directory with Markdown files:
- `rules.md` - Business rules and constraints
- `brand.md` - Brand voice and messaging guidelines
- `overrides.md` - Override instructions for specific scenarios

After creating these files, push to git and the system will:
1. Resolve the agent by `git_name`
2. Create the first version (v1.0) in the platform if it doesn't exist
3. Set it as the live version automatically

## When to Use Scenarios and Supporting Docs

### Use `policies/scenarios/` when:

The agent needs **step-by-step procedures** for specific situations:
- ✅ **E-commerce**: "Handle Returns", "Process Refunds", "Cancel Order"
- ✅ **Restaurant**: "Take Reservation", "Process To-Go Order", "Handle Allergies"
- ✅ **Support**: "Troubleshoot Login", "Reset Password", "Cancel Subscription"
- ✅ **Healthcare**: "Schedule Appointment", "Verify Insurance", "Prescription Refill"

**Each scenario = one .md file** in `policies/scenarios/`:
- `policies/scenarios/handle-returns.md`
- `policies/scenarios/process-refund.md`
- `policies/scenarios/cancel-order.md`

Then reference in `agent.yaml`:
```yaml
policies:
  scenarios_dir: policies/scenarios
```

### Use `policies/docs/` when:

The agent needs **reference information** that doesn't fit in the main policy files:
- ✅ **Product catalogs**: Lists of items, SKUs, pricing
- ✅ **Policy documents**: Return policy, shipping terms, warranty info
- ✅ **FAQs**: Common questions and answers
- ✅ **Location info**: Store hours, addresses, contact info

**Each document = one .md file** in `policies/docs/`:
- `policies/docs/product-catalog.md`
- `policies/docs/return-policy.md`
- `policies/docs/store-locations.md`

Then reference in `agent.yaml`:
```yaml
policies:
  docs_dir: policies/docs
```

### Don't use scenarios/docs when:

- ❌ Information fits in the main policy files (rules, brand, overrides)
- ❌ Simple agents with basic instructions only
- ❌ Information belongs in knowledge base (search/RAG needed)

## Code Blocks

### How Code Blocks Execute

At runtime, code block function bodies are **extracted and executed in isolation** — the platform does NOT run your `agent.py` file directly. Instead:

1. Only the **function body** of each `@agent.code_block` is stored and executed
2. The runtime wraps your code in a fresh `async def` with input parameters
3. A runtime namespace provides the default imports (see below)

This means:
- **Each code block is self-contained**: Code blocks cannot call each other. Each is an independent tool the LLM invokes separately.
- **Module-level code is not available**: Imports, constants, and helper functions defined outside the code block function are not available at runtime. The `from giga import ...` line and other module-level imports exist only for git sync and IDE support.
- **Keep everything inside the function**: Any helper logic, non-default imports, or constants must be **defined inside** the code block function body.

```python
# ❌ Wrong: Module-level helper won't be available at runtime
def format_price(amount):
    return f"${amount:.2f}"

@agent.code_block(description="Get total")
async def get_total(items: list) -> dict:
    total = format_price(sum(items))  # NameError at runtime!
    return {"assistant_message": total}

# ✅ Correct: Define helper inside the code block
@agent.code_block(description="Get total")
async def get_total(items: list) -> dict:
    def format_price(amount):
        return f"${amount:.2f}"
    total = format_price(sum(items))
    return {"assistant_message": total}
```

### Default Imports

Code blocks have access to these imports by default (no need to import):
- `json` - JSON serialization
- `httpx` - Async HTTP client
- `asyncio` - Async utilities
- `logger` - Logger with `.info()`, `.warning()`, `.error()`
- `print` - Prints to logger
- `secrets` - Team secrets dictionary (access via `secrets.get("KEY_NAME")`)
- `get_value_recursive` - Recursive dict value lookup

These are injected by the runtime — you do NOT need to import them and they are always available.

> **Note**: `secrets` has a module-level type annotation (`secrets: dict`) in the generated `agent.py` to satisfy linters and IDE tooling. Do NOT remove this annotation — without it, linters will flag `secrets` as undefined.

### Variable Store

**IMPORTANT**: Variables are accessed directly as module-level globals, NOT through a `store` parameter.

The exporter automatically generates type annotations in `agent.py` for IDE intellisense:
```python
# --- Variable Store ---
# Global variables available throughout the conversation.
# These annotations provide IDE intellisense for code blocks.
user_id: Optional[str]
cart_items: list
# --- End Variable Store ---
```

**The Pydantic schema in `schemas.py` is the source of truth.** While you can manually edit the annotations (as long as they're in sync with schemas.py), they will be regenerated on export. It's recommended to update `schemas.py` and let the exporter regenerate the annotations automatically.

### Schemas

All Pydantic schemas are defined in `schemas.py`. **Every class imported by `agent.py` must exist in this file.**

The exporter generates imports in `agent.py` for these schema types:
- `Variables` - Global variable store (if agent has variables)
- `InitializationSchema` - Initialization values (if agent uses initialization)
- `{CodeBlockName}InputSchema` - Input schemas for code blocks

```python
from pydantic import BaseModel, Field
from typing import Optional

class Variables(BaseModel):
    """
    Global variables available throughout the conversation.
    This is the SOURCE OF TRUTH for the variable store.
    """
    user_id: Optional[str] = Field(default="", description="User identifier")
    cart_items: list = Field(default_factory=list, description="Shopping cart")


class InitializationSchema(BaseModel):
    """
    Schema for initialization values passed at conversation start.
    Define fields that can be passed via initialization_values.

    Voice/Multi-modal agents automatically include:
    - to_number: The phone number being called
    - from_number: The caller's phone number
    Always include these fields for voice/multi-modal agents.
    """
    pass  # Add fields as needed


class MyCodeBlockInputSchema(BaseModel):
    """
    Input schema for my_code_block.
    This is the SOURCE OF TRUTH for code block inputs.
    """
    query: str = Field(description="Search query")
    limit: int = Field(default=10, description="Max results", ge=1, le=100)
```

> **Tip**: Use `default=""` for optional string fields instead of `default=None`. This avoids "None" appearing in interpolated messages.

> **Note**: If `agent.py` imports a schema class that doesn't exist in `schemas.py`, the git sync import will fail with an ImportError.

### Code Block Implementation

**Function signatures are for IDE intellisense only. The `input_schema` is the source of truth.**

```python
@agent.code_block(
    description="Search for items",
    input_schema=MyCodeBlockInputSchema,  # SOURCE OF TRUTH for inputs
)
async def my_code_block(query: str, limit: int = 10) -> dict:
    """
    Code blocks should NOT use a 'store' parameter.
    Access variable store directly as module-level globals.
    """
    # ✅ Correct: Access variables directly
    current_user = user_id
    cart = cart_items

    # ✅ Correct: Update variables directly
    user_id = "user_123"
    cart_items.append({"item": "found"})

    # ❌ Wrong: Don't use store parameter
    # store.user_id or store['user_id']

    return CodeBlockResult(message=f"Found items for {query}")
```

**Key Points**:
- `schemas.py` is the source of truth for both variable store and code block inputs
- Function signatures (parameters) are for IDE intellisense only - `input_schema` validates at runtime
- Variable store annotations in `agent.py` can be manually edited (must stay in sync with schemas.py)
- Annotations are regenerated on export, so updating `schemas.py` is recommended over manual edits

### Using Shared Code Blocks

Shared code blocks can be imported and used within your agent's code blocks using `agent.use()`:

```python
# agent.py
from giga import Agent
from shared.code.format_reservation import format_reservation
from shared.code.calculate_total import calculate_total

agent = Agent(name="My Agent", config="agent.yaml")

# Register shared code blocks with the agent
agent.use(format_reservation, calculate_total)

@agent.code_block(description="Process reservation")
async def process_reservation(date: str, time: str) -> dict:
    # Now you can call the shared code block!
    result = await format_reservation(date=date, time=time, party_size=4)
    return result
```

**How it works:**
1. Import the function from `shared.code.{name}`
2. Call `agent.use(func1, func2, ...)` to register them
3. Call the functions directly in your code blocks

**Note:** The shared code must exist in `shared/code/{name}/` in the repository. When you push, the system links the agent to the shared code block.

### Using Shared Actions

Define actions once in `shared/actions.py` and register them per agent using `agent.register_action()`:

```python
# shared/actions.py
from giga import api

get_user = api(
    name="get_user",
    url="https://api.example.com/users/{user_id}",
    description="Fetch user information",
    method="GET",
)
```

```python
# agent.py
from giga import Agent
from shared.actions import get_user

agent = Agent(name="Support Agent", config="agent.yaml")
agent.register_action(get_user, is_available_to_llm=True)
```

> **⚠️ CRITICAL:** Never define actions using `api()` in `agent.py`. Always define in `shared/actions.py` and import them.

### Limitations

**Code blocks have some constraints:**

- **Actions belong in shared/actions.py**: Never define actions using `api()` in `agent.py` - always define in `shared/actions.py` and import them
- **Cannot call other agent code blocks**: One code block cannot invoke another code block directly. Each is a separate tool for the LLM.
- **Shared code must be registered**: Use `agent.use()` to register shared code before using it.

```python
# ✅ Correct: Actions in shared/actions.py
from shared.actions import get_user
agent.register_action(get_user, is_available_to_llm=True)

# ✅ Correct: Use agent.use() for shared code
from shared.code.calculate_total import calculate_total
agent.use(calculate_total)

@agent.code_block(description="Get cart total")
async def get_cart_total() -> dict:
    total = await calculate_total(items=cart_items)
    return {"assistant_message": f"Your total is ${total}"}

# ❌ Wrong: Defining actions in agent.py
from giga import api
my_action = api(name="my_action", url="...", method="GET")  # DON'T DO THIS

# ❌ Wrong: Cannot call other @agent.code_block functions
# result = await other_code_block()  # This won't work
```

## Sync Behavior

### Version Detection

When you sync changes from git:
- **New version created**: If the agent config differs from the latest version in the database
- **Skipped**: If no changes detected (identical to latest version)
- **Fields compared**: Policies, code blocks, schemas, voice config, etc.
- **Fields ignored**: Metadata like `created_at`, `updated_at`, `created_by`

### Git Name Resolution

Agents and shared resources are resolved by `git_name` (not template_id):
1. System checks if a resource with the same `git_name` exists in the team
2. If it exists, updates that resource
3. If not, creates a new resource with a generated internal ID (e.g., `agent_template_xxx`, `action_xxx`)
4. Re-export automatically pushes any generated IDs back to git
5. Future syncs will match by ID/git_name and update the existing resource

This enables a **git-first workflow**: create resources in your editor, push to git, and the platform automatically provisions them.

### Rebuild Behavior

After importing agents, the system automatically:
1. Queues prompt regeneration for modified agents
2. Recomputes shared policies that were updated

## Modifying Agents

### Policies

Edit Markdown files in `policies/`:
- `rules.md` - Business rules
- `brand.md` - Brand voice and messaging
- `overrides.md` - Override instructions

All policy files use standard Markdown format with support for:
- Headings (`# Heading`)
- Lists (`- Item` or `1. Item`)
- Bold/Italic (`**bold**`, `*italic*`)
- Code blocks (` ```code``` `)

**IMPORTANT - Custom Inline Syntax:**
To reference variables or actions in your policies, use these special formats:
- **Variables/Mentions**: `{@variableName}` - e.g., `{@customer_name}`, `{@order_id}`
- **Actions/Tools**: `{actionName()}` - e.g., `{searchKnowledgeBase()}`, `{transferToHuman()}`

These are **automatically converted** to the correct format when imported. Do NOT use plain text like "customer_name" or "searchKnowledgeBase()" - always use the curly brace syntax!

### Supporting Documents

Add/edit Markdown files in `policies/docs/`. **The filename (without .md) becomes the document name.**

**Examples**:
- `policies/docs/product-catalog.md` → Document named "product-catalog"
- `policies/docs/return-policy.md` → Document named "return-policy"
- `policies/docs/faq.md` → Document named "faq"

**Example content** (`policies/docs/product-catalog.md`):
```markdown
# Product Catalog

Our product catalog includes:
- Product A: Description here
- Product B: Description here

Use {@customer_name} to reference the customer's name.
```

### Scenarios (SOPs)

Add/edit Markdown files in `policies/scenarios/`. **The filename (without .md) becomes the scenario name in the UI.**

**Examples** - create separate files for each scenario:
- `policies/scenarios/handle-returns.md` → Scenario named "handle-returns"
- `policies/scenarios/process-order.md` → Scenario named "process-order"
- `policies/scenarios/book-reservation.md` → Scenario named "book-reservation"
- `policies/scenarios/handle-complaint.md` → Scenario named "handle-complaint"

**Example content** (`policies/scenarios/handle-returns.md`):
```markdown
# Handle Returns

## Steps

1. Verify customer identity
2. Check return policy eligibility
3. Process the return using {processReturn()}

**Important:** Always get verbal confirmation before processing.
```

## Validation Rules

### Enum Values

Some fields only accept specific values:

| Field | Valid Values | Invalid Examples |
|-------|-------------|------------------|
| **identity_config.identities[].gender** | `male`, `female` | ❌ `neutral`, `other`, `non-binary` |
| **identity_config.identities[].voice_model** | provider-specific model IDs (for selected `voice_provider`) | ❌ model from a different provider |
| **identity_config.strategy** | `random` | ❌ `round_robin`, `weighted` |
| **voice_config.background_sound_config.sound** | `none`, `call_center`, `coffee_shop` | ❌ `office`, `cafe`, `restaurant` |
| **initial_speaker** | `AI_FIRST`, `HUMAN_FIRST`, `STATIC` | ❌ `USER_FIRST`, `AI`, `HUMAN` |
| **agent_type** | `CHAT`, `VOICE`, `MULTI_MODAL`, `REASONING` | ❌ `chat`, `voice` (lowercase) |

### Character Restrictions

Different fields have different character restrictions:

| Field | Allowed Characters | Example |
|-------|-------------------|---------|
| **Transfer reason name** | Letters, numbers, spaces, `_` only | `technical_issue`, `billing_help` |
| **Transfer reason description** | Letters, numbers, spaces, `_,.-:()[]'!?` | `When customer needs help!` ✅ |
| **Close reason name** | Letters, numbers, spaces, `_` only | `issue_resolved`, `customer_hung_up` |
| **Close reason description** | Letters, numbers, spaces, `_` **ONLY** | `Customers issue was resolved` ✅ |

**Common mistakes:**

```yaml
# ❌ Wrong: Apostrophe in close reason description
close_reasons:
  - name: issue_resolved
    description: Customer's issue was resolved  # FAILS: apostrophe not allowed

# ✅ Correct: Remove apostrophe
close_reasons:
  - name: issue_resolved
    description: Customers issue was resolved  # OK

# ✅ Correct: Transfer reasons allow more characters
transfer_reasons:
  - name: billing_help
    description: Customer needs billing help (urgent)!  # OK: ()! allowed for transfer
```

## Best Practices

1. **SDK version in requirements.txt** - The giga-sdk package is installed from GitHub, version-pinned for stability
2. **Actions in shared/actions.py ONLY** - Never define actions in `agent.py` files
3. **Use descriptive names** - Folder names become resource identifiers
4. **Test locally first** - Use the platform UI to verify changes
5. **Small commits** - Make incremental changes for easier debugging
6. **Avoid special characters in close reasons** - Use simple descriptions without punctuation

## Troubleshooting

### NameError in Code Block

If you see `NameError: name 'x' is not defined` at runtime:
- **Module-level helpers/constants**: Any function, constant, or import defined outside your code block function is NOT available at runtime. Move them inside the code block function body.
- **Non-default imports**: Only `json`, `httpx`, `asyncio`, `logger`, `print`, `secrets`, and `get_value_recursive` are available. If you need other libraries, import them inside the code block.
- **Other code blocks**: You cannot call one code block from another. Each code block is a separate tool invoked by the LLM.

```python
# ✅ Import non-default libraries inside the code block
@agent.code_block(description="Parse date")
async def parse_date(date_str: str) -> dict:
    from datetime import datetime
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return {"assistant_message": f"Parsed: {dt.isoformat()}"}
```

### Import Errors

Check the import logs for specific errors. Common issues:
- Invalid YAML/JSON syntax
- Missing required fields
- Invalid Pydantic schema
- Actions defined in `agent.py` instead of `shared/actions.py`

### Prompt Not Updating

If the system prompt shows as "error":
- Check that all policy files have valid Markdown syntax
- Verify code blocks have valid Python syntax
- Check for missing required fields in schemas
- Ensure variable references use `{@variableName}` format
- Ensure action references use `{actionName()}` format

---

*This file is auto-generated on first export. Your customizations will be preserved on subsequent syncs.*
'''

    agents_md_path = output_dir / "AGENTS.md"
    # Don't overwrite if user has customized it
    if not agents_md_path.exists():
        agents_md_path.write_text(content, encoding="utf-8")
