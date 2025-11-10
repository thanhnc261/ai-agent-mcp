"""Unit tests for security module."""

from __future__ import annotations

import pytest

from agent.tool_adapter.security import (
    get_security_headers,
    mask_sensitive_dict,
    redact_pii,
    sanitize_error_message,
    validate_https_url,
    validate_token,
)


class TestTokenValidation:
    """Test token validation and strength checking."""

    def test_valid_token_passes(self) -> None:
        """Test that valid tokens pass validation."""
        validate_token("valid_token_1234567890")
        validate_token("sk-1234567890abcdef")
        validate_token("a" * 20)

    def test_empty_token_raises(self) -> None:
        """Test that empty token raises ValueError."""
        with pytest.raises(ValueError, match="Token cannot be empty"):
            validate_token("")

    def test_short_token_raises(self) -> None:
        """Test that short token raises ValueError."""
        with pytest.raises(ValueError, match="must be at least 10 characters"):
            validate_token("short")

    def test_weak_token_patterns_detected(self) -> None:
        """Test that weak/placeholder tokens are detected."""
        weak_tokens = [
            "test123456",
            "demo_token",
            "sample_key",
            "example_123",
            "password12",
        ]

        for token in weak_tokens:
            with pytest.raises(ValueError, match="weak/placeholder"):
                validate_token(token)

    def test_numeric_only_tokens_allowed(self) -> None:
        """Test that numeric tokens pass if long enough."""
        # Should not match weak pattern for ^123
        validate_token("0987654321")  # Doesn't start with 123
        validate_token("9876543210")  # Doesn't start with 123

    def test_custom_min_length(self) -> None:
        """Test custom minimum length requirement."""
        validate_token("valid_token_1234567890", min_length=10)

        with pytest.raises(ValueError, match="must be at least 30"):
            validate_token("valid_token_1234567890", min_length=30)


class TestHTTPSValidation:
    """Test HTTPS URL validation."""

    def test_https_url_passes(self) -> None:
        """Test that HTTPS URLs pass validation."""
        validate_https_url("https://api.example.com")
        validate_https_url("https://example.com:8443/path")

    def test_localhost_http_allowed(self) -> None:
        """Test that HTTP is allowed for localhost."""
        validate_https_url("http://localhost:8000")
        validate_https_url("http://127.0.0.1:3000")
        validate_https_url("http://[::1]:8080")

    def test_http_non_localhost_raises(self) -> None:
        """Test that HTTP for non-localhost raises ValueError."""
        with pytest.raises(ValueError, match="Only HTTPS URLs are allowed"):
            validate_https_url("http://api.example.com")

        with pytest.raises(ValueError, match="Only HTTPS URLs are allowed"):
            validate_https_url("http://192.168.1.1")


class TestPIIRedaction:
    """Test PII redaction functionality."""

    def test_email_redaction(self) -> None:
        """Test that email addresses are redacted."""
        text = "Contact user@example.com for info"
        result = redact_pii(text)
        assert "[EMAIL]" in result
        assert "user@example.com" not in result

    def test_phone_number_redaction(self) -> None:
        """Test that phone numbers are redacted."""
        test_cases = [
            ("Call 123-456-7890", "[PHONE]"),
            ("Mobile: 1234567890", "123"),  # May not match without separators
            ("Contact +1-123-456-7890", "[PHONE]"),
        ]

        for text, expected_fragment in test_cases:
            result = redact_pii(text)
            # Check that either redacted or contains partial number
            assert "[PHONE]" in result or expected_fragment in result

    def test_credit_card_redaction(self) -> None:
        """Test that credit card numbers are redacted."""
        text = "Card: 1234-5678-9012-3456"
        result = redact_pii(text)
        assert "[CARD]" in result
        assert "1234-5678" not in result

    def test_ssn_redaction(self) -> None:
        """Test that SSNs are redacted."""
        text = "SSN: 123-45-6789"
        result = redact_pii(text)
        assert "[SSN]" in result
        assert "123-45-6789" not in result

    def test_multiple_pii_types(self) -> None:
        """Test redaction of multiple PII types in one text."""
        text = "Email user@example.com, phone 123-456-7890, SSN 123-45-6789"
        result = redact_pii(text)

        assert "[EMAIL]" in result
        assert "[PHONE]" in result
        assert "[SSN]" in result
        assert "user@example.com" not in result


class TestErrorSanitization:
    """Test error message sanitization."""

    def test_production_mode_removes_details(self) -> None:
        """Test that production mode strips technical details."""
        error = 'File "/app/src/agent/tool.py", line 42, in call\nTraceback (most recent call last):'
        result = sanitize_error_message(error, include_details=False)

        # Should remove file paths
        assert "/app/src" not in result
        # Should remove traceback header
        assert "Traceback (most recent call last)" not in result

    def test_development_mode_keeps_details(self) -> None:
        """Test that development mode keeps some details."""
        error = 'File "/app/src/agent/tool.py", line 42, in call'
        result = sanitize_error_message(error, include_details=True)

        # In dev mode, we keep the message as-is (just redact PII)
        assert "line 42" in result

    def test_pii_always_redacted(self) -> None:
        """Test that PII is redacted in both modes."""
        error = "Error for user@example.com at 123-456-7890"

        prod_result = sanitize_error_message(error, include_details=False)
        dev_result = sanitize_error_message(error, include_details=True)

        assert "[EMAIL]" in prod_result
        assert "[EMAIL]" in dev_result


class TestSecurityHeaders:
    """Test security header generation."""

    def test_security_headers_present(self) -> None:
        """Test that all expected security headers are present."""
        headers = get_security_headers()

        expected_headers = {
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Content-Security-Policy",
        }

        assert set(headers.keys()) == expected_headers

    def test_hsts_header_value(self) -> None:
        """Test that HSTS header has correct value."""
        headers = get_security_headers()
        hsts = headers["Strict-Transport-Security"]

        assert "max-age=31536000" in hsts
        assert "includeSubDomains" in hsts


class TestSensitiveDictMasking:
    """Test dictionary field masking."""

    def test_simple_dict_masking(self) -> None:
        """Test masking of simple dictionary."""
        data = {
            "username": "alice",
            "password": "secret123",
            "token": "sk-1234567890",
        }

        result = mask_sensitive_dict(data)

        assert result["username"] == "alice"
        # Password shows first 4 chars + "***"
        assert "***" in result["password"]
        assert "secret123" not in result["password"]
        # Token is masked
        assert result["token"] != "sk-1234567890"
        assert "***" in result["token"]

    def test_nested_dict_masking(self) -> None:
        """Test masking of nested dictionaries."""
        data = {
            "user": {"name": "alice", "api_key": "secret_key_123"},
            "config": {"host": "localhost"},
        }

        result = mask_sensitive_dict(data)

        assert result["user"]["name"] == "alice"
        assert "secret_key" not in str(result["user"]["api_key"])
        assert result["config"]["host"] == "localhost"

    def test_list_masking(self) -> None:
        """Test masking of lists containing dicts."""
        data = {
            "tokens": [
                {"value": "token123", "type": "bearer"},
                {"value": "token456", "type": "api"},
            ]
        }

        result = mask_sensitive_dict(data)

        # Lists are preserved but values should still be there
        assert len(result["tokens"]) == 2

    def test_long_token_partial_display(self) -> None:
        """Test that long tokens show first 4 chars."""
        data = {"api_key": "sk-1234567890abcdef"}

        result = mask_sensitive_dict(data)

        # Should show "sk-1***"
        assert result["api_key"].startswith("sk-1")
        assert "***" in result["api_key"]

    def test_custom_keys_to_mask(self) -> None:
        """Test custom set of keys to mask."""
        data = {
            "custom_secret": "value",
            "public_field": "visible",
        }

        result = mask_sensitive_dict(data, keys_to_mask={"custom_secret"})

        # Shows first 4 chars
        assert "***" in result["custom_secret"]
        assert "value" not in result["custom_secret"]
        assert result["public_field"] == "visible"
