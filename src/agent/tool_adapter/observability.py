"""Observability configuration with structured logging.

This module provides:
- Structured logging with structlog (JSON and console formats)
- Correlation ID context management for request tracing
- Log configuration for development and production environments
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from typing import Any

import structlog

# Context variable for correlation ID tracking across async calls
correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def redact_sensitive_data(
    _: Any, __: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Redact sensitive fields from log events.

    Prevents tokens, passwords, and other secrets from being logged.

    Args:
        _: Logger (unused)
        __: Method name (unused)
        event_dict: Event dictionary to process

    Returns:
        Event dictionary with sensitive data redacted
    """
    sensitive_keys = {
        "token",
        "api_key",
        "apikey",
        "password",
        "secret",
        "authorization",
        "auth",
        "bearer",
        "anthropic_api_key",
    }

    def redact_value(key: str, value: Any) -> Any:
        """Redact value if key is sensitive."""
        if isinstance(key, str) and key.lower() in sensitive_keys:
            return "***REDACTED***"
        if isinstance(value, dict):
            return {k: redact_value(k, v) for k, v in value.items()}
        if isinstance(value, list):
            return [redact_value("", item) for item in value]
        return value

    return {k: redact_value(k, v) for k, v in event_dict.items()}


def configure_logging(log_level: str = "INFO", log_format: str = "json") -> None:
    """Configure structured logging with structlog.

    Args:
        log_level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Output format ("json" for production, "console" for development)

    Sets up:
    - Standard library logging configuration
    - Structlog processors for JSON or console output
    - Context variable merging for correlation IDs
    - Timestamp formatting
    - Stack trace rendering
    """
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, log_level.upper()),
    )

    # Processors for JSON format (production)
    json_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        redact_sensitive_data,  # Security: redact secrets
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]

    # Processors for console format (development)
    console_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S"),
        redact_sensitive_data,  # Security: redact secrets
        structlog.dev.ConsoleRenderer(),
    ]

    # Select processors based on format
    processors = json_processors if log_format == "json" else console_processors

    # Configure structlog
    structlog.configure(
        processors=processors,  # type: ignore[arg-type]
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def set_correlation_id(cid: str) -> None:
    """Set correlation ID for current async context.

    The correlation ID is used to trace requests across multiple
    service calls and log entries.

    Args:
        cid: Correlation ID (typically a UUID)
    """
    correlation_id.set(cid)


def get_correlation_id() -> str:
    """Get correlation ID from current async context.

    Returns:
        Current correlation ID or empty string if not set
    """
    return correlation_id.get()


def bind_correlation_id(cid: str) -> None:
    """Bind correlation ID to structlog context.

    This ensures the correlation ID appears in all subsequent log entries
    within the current async context.

    Args:
        cid: Correlation ID to bind
    """
    set_correlation_id(cid)
    structlog.contextvars.bind_contextvars(correlation_id=cid)


def clear_correlation_id() -> None:
    """Clear correlation ID from current context.

    Useful for cleanup after request processing is complete.
    """
    correlation_id.set("")
    structlog.contextvars.clear_contextvars()


def get_logger(name: str) -> Any:
    """Get a structured logger instance.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Structured logger instance with bound context
    """
    return structlog.get_logger(name)
