"""
Custom exception types for Temoa.

Provides specific exception classes for different error scenarios to enable
better error handling and debugging. Never use bare `except Exception` -
always catch specific exception types.
"""


class TemoaError(Exception):
    """Base exception for all Temoa errors.

    All Temoa-specific exceptions inherit from this base class.
    This allows catching all Temoa errors with a single except clause
    while still allowing system exceptions (KeyboardInterrupt, SystemExit)
    to propagate correctly.
    """
    pass


class SearchError(TemoaError):
    """Error during search operation.

    Raised when search operations fail. This includes semantic search,
    BM25 search and hybrid search operations.
    """
    pass


class ConfigError(TemoaError):
    """Configuration error.

    Raised when configuration is invalid or missing.
    Examples: config file not found, invalid JSON, missing required fields,
    vault path doesn't exist.
    """
    pass
