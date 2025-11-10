"""Type-safe configuration using Pydantic Settings.

This module provides runtime-validated configuration management with support for:
- Environment variable overrides
- YAML configuration files
- Nested configuration structures
- Type coercion and validation
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, HttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceConfig(BaseModel):
    """Configuration for a single MCP service."""

    name: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
    base_url: HttpUrl
    token: str
    manifest_path: str = "/.well-known/mcp.tools.json"
    enabled: bool = True

    @field_validator("token")
    @classmethod
    def validate_token(cls, v: str) -> str:
        """Ensure token meets minimum security requirements."""
        if not v or len(v) < 10:
            raise ValueError("Token must be at least 10 characters")
        return v


class RetryConfig(BaseModel):
    """Retry configuration for resilient HTTP calls."""

    attempts: int = Field(default=3, ge=1, le=10)
    min_wait_ms: int = Field(default=300, ge=100)
    max_wait_ms: int = Field(default=2500, ge=500)
    exponential_base: float = Field(default=2.0, ge=1.0)


class CircuitBreakerConfig(BaseModel):
    """Circuit breaker configuration for fault tolerance."""

    failure_threshold: int = Field(default=5, ge=2)
    success_threshold: int = Field(default=2, ge=1)
    reset_seconds: int = Field(default=30, ge=5)
    half_open_max_calls: int = Field(default=1, ge=1)


class CacheConfig(BaseModel):
    """Cache configuration for read operations."""

    enabled: bool = True
    read_ttl_seconds: int = Field(default=15, ge=0, le=300)
    max_size: int = Field(default=1000, ge=10)


class RuntimeConfig(BaseModel):
    """Runtime behavior configuration."""

    timeout_ms_default: int = Field(default=8000, ge=1000, le=60000)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    circuit_breaker: CircuitBreakerConfig = Field(default_factory=CircuitBreakerConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)


class FeatureFlags(BaseModel):
    """Feature toggles for optional functionality."""

    enable_hot_reload: bool = True
    enable_metrics: bool = True
    enable_tracing: bool = False


class AgentSettings(BaseSettings):
    """Main application settings with environment variable support.

    Settings are loaded in priority order:
    1. Environment variables
    2. YAML configuration file
    3. Default values
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_nested_delimiter="__",
        populate_by_name=True,
    )

    # Claude API
    anthropic_api_key: str = Field(..., alias="ANTHROPIC_API_KEY")

    # Services (loaded from YAML)
    services: list[ServiceConfig] = Field(default_factory=list)

    # Runtime configuration
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)

    # Feature flags
    feature_flags: FeatureFlags = Field(default_factory=FeatureFlags)

    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")  # "json" or "console"


# Global settings singleton
_settings: AgentSettings | None = None


def load_yaml_with_env_substitution(path: Path) -> dict[str, Any]:
    """Load YAML file with environment variable substitution.

    Supports ${VAR_NAME} syntax for environment variables.
    Raises ValueError if a required environment variable is not set.
    """
    with path.open() as f:
        content = f.read()

    # Simple environment variable substitution
    pattern = re.compile(r"\$\{([^}]+)\}")

    def replacer(match: re.Match[str]) -> str:
        env_var = match.group(1)
        value = os.getenv(env_var)
        if value is None:
            raise ValueError(f"Environment variable {env_var} not set")
        return value

    content = pattern.sub(replacer, content)
    return yaml.safe_load(content)  # type: ignore[no-any-return]


def load_settings(config_path: Path | None = None) -> AgentSettings:
    """Load settings from YAML and environment variables.

    Priority (highest to lowest):
    1. Environment variables
    2. YAML configuration file
    3. Default values

    Args:
        config_path: Path to YAML config file. Defaults to agent.config.yaml

    Returns:
        Validated AgentSettings instance

    Raises:
        ValidationError: If configuration is invalid
        FileNotFoundError: If config file doesn't exist
    """
    if config_path is None:
        config_path = Path(__file__).parent / "agent.config.yaml"

    if not config_path.exists():
        # If no config file, use environment variables only
        # API key will be loaded from environment via Pydantic Settings
        return AgentSettings()  # type: ignore[call-arg]

    yaml_data = load_yaml_with_env_substitution(config_path)

    # Parse services from YAML
    services = [ServiceConfig(**svc) for svc in yaml_data.get("services", [])]

    # Create settings with YAML data as base
    # API key will be loaded from environment via Pydantic Settings
    settings = AgentSettings(  # type: ignore[call-arg]
        services=services,
        runtime=yaml_data.get("runtime", {}),
        feature_flags=yaml_data.get("feature_flags", {}),
    )

    return settings


def get_settings() -> AgentSettings:
    """Get or create settings singleton.

    Returns the global settings instance, creating it if necessary.
    """
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings
