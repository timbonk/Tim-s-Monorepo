"""Custom exception types for git sync operations."""


class GitImportError(Exception):
    """Base exception for git import operations.

    Note: Named GitImportError to avoid shadowing Python's built-in ImportError
    which is used for module import failures.
    """
    pass


class ValidationError(GitImportError):
    """Raised when import data fails validation (missing required fields, invalid types)."""
    pass
