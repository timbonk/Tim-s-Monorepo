"""
Shared utilities for git sync operations.

Functions used across multiple git sync modules (serializers, repo_writer).
"""

from shared.utils.git_utils import to_git_name as slugify

__all__ = ["slugify"]
