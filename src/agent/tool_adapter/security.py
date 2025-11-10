"""Security utilities for authentication and data protection.

This module provides:
- Token validation and strength checking
- HTTPS enforcement
- PII detection and redaction
- Security header management
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse


def validate_token(token: str, min_length: int = 10) -> None:
    """Validate authentication token strength.

    Args:
        token: Bearer token or API key
        min_length: Minimum required token length

    Raises:
        ValueError: If token is too short or invalid
    """
    if not token:
        msg = "Token cannot be empty"
        raise ValueError(msg)

    if len(token) < min_length:
        msg = f"Token must be at least {min_length} characters (got {len(token)})"
        raise ValueError(msg)

    # Check for obviously weak tokens
    weak_patterns = [
        r"^(test|demo|sample|example)",
        r"^(123|abc|xxx|password)",
    ]

    for pattern in weak_patterns:
        if re.match(pattern, token, re.IGNORECASE):
            msg = "Token appears to be a weak/placeholder value"
            raise ValueError(msg)


def validate_https_url(url: str) -> None:
    """Enforce HTTPS for all external URLs.

    Args:
        url: URL to validate

    Raises:
        ValueError: If URL is not HTTPS (except localhost)
    """
    parsed = urlparse(url)

    # Allow http for localhost/127.0.0.1 (development)
    if parsed.hostname in ("localhost", "127.0.0.1", "::1"):
        return

    if parsed.scheme != "https":
        msg = f"Only HTTPS URLs are allowed (got {parsed.scheme}://{parsed.netloc})"
        raise ValueError(msg)


def redact_pii(text: str) -> str:
    """Redact common PII patterns from text.

    Redacts:
    - Email addresses
    - Phone numbers (US format)
    - Credit card numbers
    - Social Security Numbers (SSN)

    Args:
        text: Text to redact

    Returns:
        Text with PII redacted
    """
    # Email addresses
    text = re.sub(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "[EMAIL]",
        text,
    )

    # Phone numbers (US format)
    text = re.sub(
        r"\b(\+?1[-.]?)?\(?\d{3}\)?[-.]?\d{3}[-.]?\d{4}\b",
        "[PHONE]",
        text,
    )

    # Credit card numbers (basic pattern)
    text = re.sub(
        r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
        "[CARD]",
        text,
    )

    # SSN pattern
    return re.sub(
        r"\b\d{3}-\d{2}-\d{4}\b",
        "[SSN]",
        text,
    )


def sanitize_error_message(message: str, include_details: bool = False) -> str:
    """Sanitize error message for user display.

    Removes stack traces, file paths, and technical details.

    Args:
        message: Raw error message
        include_details: If False, strip technical details (production mode)

    Returns:
        Sanitized error message safe for user display
    """
    if not include_details:
        # Remove file paths
        message = re.sub(r'File ".*?", line \d+', "", message)

        # Remove stack traces
        message = re.sub(
            r"Traceback \(most recent call last\):.*", "", message, flags=re.DOTALL
        )

        # Remove internal paths
        message = re.sub(r"/[a-zA-Z0-9/_.-]+\.py", "", message)

    # Redact PII
    message = redact_pii(message)

    return message.strip()


def get_security_headers() -> dict[str, str]:
    """Get recommended security headers for HTTP responses.

    Returns:
        Dictionary of security header names and values
    """
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": "default-src 'self'",
    }


def mask_sensitive_dict(
    data: dict[str, Any], keys_to_mask: set[str] | None = None
) -> dict[str, Any]:
    """Mask sensitive fields in a dictionary.

    Args:
        data: Dictionary to process
        keys_to_mask: Set of keys to mask (uses defaults if None)

    Returns:
        New dictionary with sensitive values masked
    """
    if keys_to_mask is None:
        keys_to_mask = {
            "token",
            "password",
            "secret",
            "api_key",
            "apikey",
            "authorization",
            "bearer",
            "credit_card",
            "ssn",
            "cvv",
        }

    def mask_value(key: str, value: Any) -> Any:
        """Recursively mask sensitive values."""
        mask_preview_length = 4  # Number of chars to show for debugging

        if isinstance(key, str) and key.lower() in keys_to_mask:
            if isinstance(value, str):
                # Show first N chars for debugging
                if len(value) > mask_preview_length:
                    return f"{value[:mask_preview_length]}***"
                return "***"
            return "***"

        if isinstance(value, dict):
            return {k: mask_value(k, v) for k, v in value.items()}

        if isinstance(value, list):
            return [mask_value("", item) for item in value]

        return value

    return {k: mask_value(k, v) for k, v in data.items()}
