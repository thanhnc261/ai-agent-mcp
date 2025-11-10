"""Unit tests for settings module."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from agent.config.settings import (
    AgentSettings,
    CacheConfig,
    CircuitBreakerConfig,
    FeatureFlags,
    RetryConfig,
    RuntimeConfig,
    ServiceConfig,
    load_yaml_with_env_substitution,
)


class TestServiceConfig:
    """Test ServiceConfig model."""

    def test_valid_service_config(self) -> None:
        """Valid service configuration should be accepted."""
        service = ServiceConfig(
            name="odoo",
            base_url="https://mcp-odoo.test.com",
            token="valid_token_123456",
        )

        assert service.name == "odoo"
        assert str(service.base_url) == "https://mcp-odoo.test.com/"
        assert service.enabled is True

    def test_token_too_short(self) -> None:
        """Token shorter than 10 characters should fail."""
        with pytest.raises(ValidationError) as exc_info:
            ServiceConfig(name="odoo", base_url="https://test.com", token="short")

        assert "at least 10 characters" in str(exc_info.value)

    def test_invalid_service_name_pattern(self) -> None:
        """Service name must match pattern."""
        with pytest.raises(ValidationError):
            ServiceConfig(
                name="Invalid-Name",
                base_url="https://test.com",
                token="valid_token_123",
            )

    def test_custom_manifest_path(self) -> None:
        """Custom manifest path should be accepted."""
        service = ServiceConfig(
            name="custom",
            base_url="https://test.com",
            token="valid_token_123",
            manifest_path="/custom/path/manifest.json",
        )

        assert service.manifest_path == "/custom/path/manifest.json"


class TestRetryConfig:
    """Test RetryConfig model."""

    def test_default_values(self) -> None:
        """Default retry configuration should be valid."""
        retry = RetryConfig()

        assert retry.attempts == 3
        assert retry.min_wait_ms == 300
        assert retry.max_wait_ms == 2500
        assert retry.exponential_base == 2.0

    @pytest.mark.parametrize("attempts", [0, 11])
    def test_invalid_attempts_range(self, attempts: int) -> None:
        """Attempts must be between 1 and 10."""
        with pytest.raises(ValidationError):
            RetryConfig(attempts=attempts)

    def test_custom_values(self) -> None:
        """Custom retry values should be accepted."""
        retry = RetryConfig(
            attempts=5, min_wait_ms=500, max_wait_ms=5000, exponential_base=3.0
        )

        assert retry.attempts == 5
        assert retry.exponential_base == 3.0


class TestCircuitBreakerConfig:
    """Test CircuitBreakerConfig model."""

    def test_default_values(self) -> None:
        """Default circuit breaker configuration should be valid."""
        breaker = CircuitBreakerConfig()

        assert breaker.failure_threshold == 5
        assert breaker.success_threshold == 2
        assert breaker.reset_seconds == 30

    @pytest.mark.parametrize("threshold", [0, 1])
    def test_invalid_failure_threshold(self, threshold: int) -> None:
        """Failure threshold must be at least 2."""
        with pytest.raises(ValidationError):
            CircuitBreakerConfig(failure_threshold=threshold)


class TestCacheConfig:
    """Test CacheConfig model."""

    def test_default_values(self) -> None:
        """Default cache configuration should be valid."""
        cache = CacheConfig()

        assert cache.enabled is True
        assert cache.read_ttl_seconds == 15
        assert cache.max_size == 1000

    def test_disabled_cache(self) -> None:
        """Cache can be disabled."""
        cache = CacheConfig(enabled=False)
        assert cache.enabled is False

    @pytest.mark.parametrize("ttl", [-1, 301])
    def test_invalid_ttl_range(self, ttl: int) -> None:
        """TTL must be between 0 and 300 seconds."""
        with pytest.raises(ValidationError):
            CacheConfig(read_ttl_seconds=ttl)


class TestRuntimeConfig:
    """Test RuntimeConfig model."""

    def test_default_values(self) -> None:
        """Default runtime configuration should be valid."""
        runtime = RuntimeConfig()

        assert runtime.timeout_ms_default == 8000
        assert runtime.retry.attempts == 3
        assert runtime.circuit_breaker.failure_threshold == 5
        assert runtime.cache.enabled is True

    def test_nested_config_override(self) -> None:
        """Nested configuration can be overridden."""
        runtime = RuntimeConfig(
            timeout_ms_default=10000,
            retry=RetryConfig(attempts=5),
            cache=CacheConfig(enabled=False),
        )

        assert runtime.timeout_ms_default == 10000
        assert runtime.retry.attempts == 5
        assert runtime.cache.enabled is False


class TestFeatureFlags:
    """Test FeatureFlags model."""

    def test_default_values(self) -> None:
        """Default feature flags should be set correctly."""
        flags = FeatureFlags()

        assert flags.enable_hot_reload is True
        assert flags.enable_metrics is True
        assert flags.enable_tracing is False

    def test_custom_flags(self) -> None:
        """Custom feature flags should be accepted."""
        flags = FeatureFlags(
            enable_hot_reload=False, enable_metrics=False, enable_tracing=True
        )

        assert flags.enable_hot_reload is False
        assert flags.enable_tracing is True


class TestAgentSettings:
    """Test AgentSettings model."""

    def test_minimal_settings(self) -> None:
        """Settings with only API key should be valid."""
        settings = AgentSettings(anthropic_api_key="test_key_1234567890")

        assert settings.anthropic_api_key == "test_key_1234567890"
        assert settings.services == []
        assert settings.log_level == "INFO"

    def test_missing_api_key(self) -> None:
        """Missing API key should fail validation."""
        with pytest.raises(ValidationError) as exc_info:
            AgentSettings()  # type: ignore[call-arg]

        # Check for either field name or alias in error
        error_str = str(exc_info.value)
        assert "anthropic_api_key" in error_str or "ANTHROPIC_API_KEY" in error_str

    def test_with_services(self) -> None:
        """Settings with services should be accepted."""
        settings = AgentSettings(
            anthropic_api_key="test_key_1234567890",
            services=[
                ServiceConfig(
                    name="odoo",
                    base_url="https://test.com",
                    token="valid_token_123",
                )
            ],
        )

        assert len(settings.services) == 1
        assert settings.services[0].name == "odoo"

    def test_custom_log_settings(self) -> None:
        """Custom log settings should be accepted."""
        settings = AgentSettings(
            anthropic_api_key="test_key_1234567890",
            log_level="DEBUG",
            log_format="console",
        )

        assert settings.log_level == "DEBUG"
        assert settings.log_format == "console"


class TestYAMLLoading:
    """Test YAML loading with environment variable substitution."""

    def test_env_substitution(self, tmp_path: Path, monkeypatch: Any) -> None:
        """Environment variables should be substituted in YAML."""
        # Set environment variables
        monkeypatch.setenv("TEST_URL", "https://test.com")
        monkeypatch.setenv("TEST_TOKEN", "token123")

        # Create YAML file
        yaml_file = tmp_path / "test.yaml"
        yaml_file.write_text(
            """
service:
  url: ${TEST_URL}
  token: ${TEST_TOKEN}
"""
        )

        # Load and check
        data = load_yaml_with_env_substitution(yaml_file)

        assert data["service"]["url"] == "https://test.com"
        assert data["service"]["token"] == "token123"

    def test_missing_env_variable(self, tmp_path: Path) -> None:
        """Missing environment variable should raise error."""
        yaml_file = tmp_path / "test.yaml"
        yaml_file.write_text("value: ${NONEXISTENT_VAR}")

        with pytest.raises(ValueError) as exc_info:
            load_yaml_with_env_substitution(yaml_file)

        assert "NONEXISTENT_VAR" in str(exc_info.value)

    def test_multiple_substitutions(self, tmp_path: Path, monkeypatch: Any) -> None:
        """Multiple environment variables should be substituted."""
        monkeypatch.setenv("VAR1", "value1")
        monkeypatch.setenv("VAR2", "value2")
        monkeypatch.setenv("VAR3", "value3")

        yaml_file = tmp_path / "test.yaml"
        yaml_file.write_text(
            """
a: ${VAR1}
b: ${VAR2}
c: ${VAR3}
"""
        )

        data = load_yaml_with_env_substitution(yaml_file)

        assert data["a"] == "value1"
        assert data["b"] == "value2"
        assert data["c"] == "value3"
