"""
Giga_support-specific message types.

For shared types (OpenAIMessage, TextInput, etc.), import from shared.schemas.
For frontend display messages with ui_meta/logs, see display_types.py.
"""
from typing import Literal

from shared.schemas.tools import LogLine, ToolLogs

# Giga support-specific types

ExternalMessageRole = Literal["unknown", "bot"]

# Re-export for backward compatibility
__all__ = ["LogLine", "ToolLogs", "ExternalMessageRole"]
