"""
Python wrapper for server-blocknote CLI.

Provides markdown <-> BlockNote conversion and validation utilities.
All operations are batched - send multiple inputs in one call to avoid
starting Node.js multiple times.
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Path to the blocknote CLI
# Modal: Use /app/blocknote (files copied to image at build time)
# Local dev/CI: Fall back to relative path (files are in same directory)
_MODAL_CLI_PATH = Path("/app/blocknote")
if _MODAL_CLI_PATH.exists():
    BLOCKNOTE_CLI_PATH = _MODAL_CLI_PATH
else:
    BLOCKNOTE_CLI_PATH = Path(__file__).parent


@dataclass
class ValidationError:
    path: str
    message: str


@dataclass
class ValidationResult:
    valid: bool
    errors: list[ValidationError]


@dataclass
class MarkdownInput:
    """Input for markdown to blocks conversion."""
    markdown: str
    available_mentions: list[str] | None = None
    available_actions: list[str] | None = None


class BlockNoteError(Exception):
    """Raised when the BlockNote CLI fails."""
    pass


def _is_cli_error(result: Any) -> bool:
    """Check if a CLI result is an error object."""
    return isinstance(result, dict) and result.get("success") is False and "error" in result


def _serialize_markdown_inputs(inputs: list[MarkdownInput]) -> list[dict[str, Any]]:
    """Convert MarkdownInput objects to JSON-serializable dicts."""
    result = []
    for inp in inputs:
        d: dict[str, Any] = {"markdown": inp.markdown}
        if inp.available_mentions is not None:
            d["availableMentions"] = inp.available_mentions
        if inp.available_actions is not None:
            d["availableActions"] = inp.available_actions
        result.append(d)
    return result


def _run_cli(command: str, inputs: list[dict[str, Any]]) -> list[Any]:
    """Run the blocknote CLI with the given command and inputs.

    Spawns a new Node.js process for each call (one-shot mode).
    """
    cli_path = BLOCKNOTE_CLI_PATH / "cli.ts"

    result = subprocess.run(
        ["npx", "tsx", str(cli_path), command],
        input=json.dumps(inputs),
        capture_output=True,
        text=True,
        cwd=str(BLOCKNOTE_CLI_PATH),
    )

    # Always try to parse stdout - errors are written there as JSON too
    try:
        output = json.loads(result.stdout)
    except json.JSONDecodeError as e:
        # If we can't parse stdout and the CLI failed, include stderr
        if result.returncode != 0:
            raise BlockNoteError(f"CLI failed (exit {result.returncode}): {result.stderr}") from e
        raise BlockNoteError(f"Failed to parse CLI output: {result.stdout}") from e

    # Check for error in the parsed output
    if isinstance(output, dict) and "error" in output:
        raise BlockNoteError(output["error"])

    return output


def markdown_to_blocks(inputs: list[MarkdownInput]) -> list[list[dict[str, Any]] | dict[str, Any]]:
    """
    Convert markdown documents to BlockNote blocks.

    Args:
        inputs: List of MarkdownInput with markdown and optional mentions/actions

    Returns:
        List of results - each element is either:
        - A list of blocks (successful conversion)
        - An error dict with {"error": "...", "success": false} (failed conversion)
    """
    input_dicts = _serialize_markdown_inputs(inputs)
    results = _run_cli("markdownToBlocks", input_dicts)

    # Return raw results from CLI - caller handles per-record errors
    output = []
    for r in results:
        if _is_cli_error(r):
            # Failed conversion - return error dict as-is
            output.append(r)
        elif isinstance(r, dict):
            # Successful conversion - extract blocks
            output.append(r.get("blocks", []))
        else:
            # Unexpected format - treat as empty
            output.append([])

    return output


def blocks_to_markdown(blocks_list: list[list[dict[str, Any]]]) -> list[str | dict[str, Any]]:
    """
    Convert BlockNote documents to markdown.

    Args:
        blocks_list: List of block arrays to convert

    Returns:
        List of results - each element is either:
        - A markdown string (successful conversion)
        - An error dict with {"error": "...", "success": false} (failed conversion)
    """
    input_dicts = [{"blocks": blocks} for blocks in blocks_list]
    results = _run_cli("blocksToMarkdown", input_dicts)

    # Return raw results from CLI - caller handles per-record errors
    output = []
    for r in results:
        if _is_cli_error(r):
            # Failed conversion - return error dict as-is
            output.append(r)
        elif isinstance(r, dict):
            # Successful conversion - extract markdown
            output.append(r.get("markdown", ""))
        else:
            # Unexpected format - treat as empty
            output.append("")

    return output


def validate_blocks(blocks_list: list[list[dict[str, Any]]]) -> list[ValidationResult]:
    """
    Validate BlockNote documents for markdown compatibility.

    Args:
        blocks_list: List of block arrays to validate

    Returns:
        List of ValidationResult, one per input

    Raises:
        BlockNoteError: If any validation call fails
    """
    input_dicts = [{"blocks": blocks} for blocks in blocks_list]
    results = _run_cli("validate", input_dicts)

    # Check for per-result errors (CLI returns errors inline)
    validation_results = []
    for i, r in enumerate(results):
        if _is_cli_error(r):
            raise BlockNoteError(f"Validation {i} failed: {r['error']}")

        validation_results.append(
            ValidationResult(
                valid=r.get("valid", False),
                errors=[
                    ValidationError(path=e["path"], message=e["message"])
                    for e in r.get("errors", [])
                ],
            )
        )

    return validation_results
