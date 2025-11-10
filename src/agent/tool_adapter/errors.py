"""Custom exceptions for tool adapter operations.

This module defines specific exception types for different failure scenarios
to enable proper error handling and user feedback.
"""

from __future__ import annotations


class ToolAdapterError(Exception):
    """Base exception for all tool adapter errors."""


class NetworkError(ToolAdapterError):
    """Raised when network connectivity issues occur."""


class TimeoutError(ToolAdapterError):
    """Raised when a request exceeds the configured timeout."""


class UpstreamError(ToolAdapterError):
    """Raised when upstream service returns an error."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        """Initialize upstream error.

        Args:
            message: Error message
            status_code: HTTP status code from upstream service
        """
        super().__init__(message)
        self.status_code = status_code


class ValidationError(ToolAdapterError):
    """Raised when input or output validation fails."""


class CircuitOpenError(ToolAdapterError):
    """Raised when circuit breaker is open and rejecting requests."""


class RateLimitError(ToolAdapterError):
    """Raised when rate limit is exceeded."""


class ManifestError(ToolAdapterError):
    """Raised when manifest loading or parsing fails."""


class SchemaValidationError(ValidationError):
    """Raised when JSON Schema validation fails."""

    def __init__(self, message: str, schema_path: str | None = None) -> None:
        """Initialize schema validation error.

        Args:
            message: Error message
            schema_path: JSON path where validation failed
        """
        super().__init__(message)
        self.schema_path = schema_path
