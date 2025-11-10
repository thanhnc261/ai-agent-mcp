# AI Agent ↔ MCP Integration — Final Implementation Plan (2025)

> **Document Version:** 2.0
> **Last Updated:** 2025-11-08
> **Status:** Production-Ready Blueprint

## Executive Summary

This document provides a comprehensive, production-ready implementation plan for building a robust AI Agent that integrates with multiple HTTP-based MCP (Model Context Protocol) servers. The plan incorporates 2025 Python best practices, modern tooling, and industry-standard patterns.

**Key Improvements from v1.0:**
- Modern tooling: UV package manager, Ruff linter, enhanced testing
- Production-ready architecture: src/ layout, multi-stage Docker, pre-commit hooks
- Type-safe configuration: Pydantic Settings
- Enhanced observability: Structured logging with correlation IDs
- Comprehensive testing: Async fixtures, contract testing, resilience testing

---

## Table of Contents

1. [Project Standards & Best Practices](#1-project-standards--best-practices)
2. [Technology Stack & Tooling](#2-technology-stack--tooling)
3. [Project Structure](#3-project-structure)
4. [Configuration Management](#4-configuration-management)
5. [Phase-by-Phase Implementation](#5-phase-by-phase-implementation)
6. [Testing Strategy](#6-testing-strategy)
7. [CI/CD Pipeline](#7-cicd-pipeline)
8. [Security Standards](#8-security-standards)
9. [Observability Requirements](#9-observability-requirements)
10. [Deployment & Rollout](#10-deployment--rollout)
11. [Developer Runbook](#11-developer-runbook)

---

## 1) Project Standards & Best Practices

### 1.1 Core Principles

**Code Quality Standards:**
- Python ≥ 3.11 with **full type annotations** (strict mypy)
- No `any` or `unknown` types in TypeScript-adjacent patterns
- Avoid TypeScript `class` patterns; use dataclasses/Pydantic models
- Prioritize **readable, understandable code** over clever solutions
- Comprehensive comments for complex logic and edge cases
- **NEVER** include emojis in code, logs, or commit messages

**Development Workflow (CRITICAL):**
```bash
# Required sequence before EVERY commit:
make format    # Auto-fix formatting
make lint      # Check code quality
make typecheck # Validate types
make test      # Run full test suite
```

**Testing Philosophy:**
- Every test: atomic, self-contained, single functionality
- Use parameterization for multiple examples of same behavior
- Use separate tests for different functionality pieces
- **ALWAYS** put imports at top of file
- **NEVER** add `@pytest.mark.asyncio` (configured globally via `asyncio_mode = "auto"`)
- Features don't exist unless they're tested AND documented

**Git & CI Standards:**
- Pre-commit hooks are **required** (installed automatically)
- Never amend commits to fix pre-commit failures
- Commit messages: brief headlines, focus on WHAT changed
- PR structure: 1-2 paragraphs (problem + solution), focused code example
- No bullet summaries, no verbose "closes/fixes" statements

### 1.2 Why These Standards Matter

**UV Package Manager (10-100x faster than pip/poetry):**
- Rust-based, replaces pip, pip-tools, pipx, poetry, pyenv, virtualenv
- Automatic Python version downloads and global module caching
- Industry standard for 2025 Python development

**src/ Layout (Production Standard):**
- Prevents accidental imports from development directory
- Ensures tests run against installed version (catches packaging issues)
- Cleaner package distribution (no test files in wheels)
- PyPA recommendation for production packages

**Ruff (10-100x faster than Black/Flake8/isort combined):**
- Consolidates Black, Flake8, isort, pyupgrade, bandit, and more
- Single configuration in pyproject.toml
- Rust-based performance with Python ecosystem compatibility

**Pydantic Settings (Type-Safe Configuration):**
- Runtime validation of all configuration values
- Environment variable parsing with type coercion
- Clear error messages for misconfiguration
- IDE autocomplete support for settings

---

## 2) Technology Stack & Tooling

### 2.1 Core Dependencies

```toml
[project]
name = "ai-agent-mcp"
version = "0.1.0"
description = "Production-ready AI Agent with MCP Integration"
requires-python = ">=3.11"

dependencies = [
    "claude-agent-sdk>=0.1.0",      # Anthropic's official agent SDK
    "anthropic>=0.40.0",             # Claude API client
    "httpx[http2]>=0.27.0",          # Async HTTP with HTTP/2 support
    "pydantic>=2.10.0",              # Data validation
    "pydantic-settings>=2.7.0",      # Type-safe settings
    "jsonschema>=4.23.0",            # JSON Schema validation
    "tenacity>=9.0.0",               # Retry logic with backoff
    "aiolimiter>=1.2.0",             # Async rate limiting
    "pyyaml>=6.0.2",                 # YAML parsing
    "structlog>=25.0.0",             # Structured logging
    "python-dotenv>=1.0.1",          # Environment variables
    "typer>=0.15.0",                 # CLI framework
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3.0",
    "pytest-asyncio>=0.25.0",
    "pytest-cov>=6.0.0",
    "respx>=0.22.0",              # HTTP mocking for tests
    "mypy>=1.13.0",
    "ruff>=0.14.0",
    "pre-commit>=4.0.0",
    "types-pyyaml",
    "inline-snapshot>=0.13.0",    # Snapshot testing
]
```

### 2.2 Package Manager: UV

**Installation:**
```bash
# Install UV
curl -LsSf https://astral.sh/uv/install.sh | sh

# Initialize project with src/ layout
uv init --package ai-agent-mcp
cd ai-agent-mcp

# Add dependencies
uv add claude-agent-sdk anthropic httpx[http2] pydantic pydantic-settings \
       jsonschema tenacity aiolimiter pyyaml structlog python-dotenv typer

# Add dev dependencies
uv add --dev pytest pytest-asyncio pytest-cov respx mypy ruff pre-commit \
             types-pyyaml inline-snapshot

# Install pre-commit hooks
uv run pre-commit install
```

**Key UV Commands:**
```bash
uv sync              # Install all dependencies (respects lock file)
uv sync --frozen     # Install without updating lock file
uv sync --upgrade    # Update dependencies
uv add <package>     # Add new dependency
uv run <command>     # Run command in virtual environment
uv lock              # Generate/update lock file
```

### 2.3 Development Tools

**Linting & Formatting: Ruff**

Configuration in `pyproject.toml`:
```toml
[tool.ruff]
line-length = 88
target-version = "py311"
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "F",   # pyflakes
    "I",   # isort
    "N",   # pep8-naming
    "UP",  # pyupgrade
    "B",   # flake8-bugbear
    "A",   # flake8-builtins
    "C4",  # flake8-comprehensions
    "DTZ", # flake8-datetimez
    "EM",  # flake8-errmsg
    "ISC", # flake8-implicit-str-concat
    "PIE", # flake8-pie
    "RSE", # flake8-raise
    "RET", # flake8-return
    "SIM", # flake8-simplify
    "ARG", # flake8-unused-arguments
    "PL",  # pylint
    "TRY", # tryceratops
    "RUF", # ruff-specific rules
]
ignore = [
    "E501",   # line too long (handled by formatter)
    "TRY003", # long messages in exceptions
]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["PLR2004", "S101", "ARG001"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
```

**Type Checking: mypy**

```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_any_generics = false
exclude = ["tests/"]

[[tool.mypy.overrides]]
module = "tenacity.*"
ignore_missing_imports = true
```

**Pre-commit Hooks**

`.pre-commit-config.yaml`:
```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.14.4
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.13.0
    hooks:
      - id: mypy
        additional_dependencies: [pydantic, pydantic-settings, types-pyyaml]
```

---

## 3) Project Structure

### 3.1 Repository Layout (src/ Layout)

```
ai-agent-mcp/
├── src/
│   └── agent/
│       ├── __init__.py
│       ├── app.py                      # Agent bootstrap (Claude Agent SDK)
│       ├── cli.py                      # CLI entrypoint
│       │
│       ├── tool_adapter/
│       │   ├── __init__.py
│       │   ├── registry.py             # Dynamic tool registry
│       │   ├── caller.py               # Resilient HTTP caller
│       │   ├── schemas.py              # Pydantic models & JSON Schema helpers
│       │   ├── errors.py               # Normalized error types
│       │   ├── observability.py        # Structured logging & metrics
│       │   ├── resilience.py           # Circuit breaker & retry logic
│       │   └── cache.py                # Optional read cache
│       │
│       └── config/
│           ├── __init__.py
│           ├── settings.py             # Pydantic Settings models
│           ├── agent.config.yaml       # Service configuration
│           └── prompts/
│               └── system_prompt.txt   # Agent system prompt
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                     # Shared pytest fixtures
│   ├── unit/
│   │   ├── test_schemas.py
│   │   ├── test_registry.py
│   │   └── test_resilience.py
│   ├── integration/
│   │   ├── test_contracts.py           # Manifest validation
│   │   ├── test_tool_calls.py          # End-to-end tool execution
│   │   └── test_hot_reload.py
│   └── fixtures/
│       ├── manifests/                  # Mock MCP manifests
│       └── responses.json              # Mock HTTP responses
│
├── manifests/                          # Example MCP manifests for dev
│   ├── odoo/
│   │   └── .well-known/
│   │       └── mcp.tools.json
│   └── salesforce/
│       └── .well-known/
│           └── mcp.tools.json
│
├── ops/
│   ├── .env.example
│   ├── docker/
│   │   ├── Dockerfile
│   │   └── docker-compose.yml
│   └── k8s/                            # Kubernetes manifests (optional)
│       ├── deployment.yaml
│       └── service.yaml
│
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
│
├── docs/
│   ├── architecture.md
│   ├── mcp-contract.md
│   └── runbook.md
│
├── pyproject.toml
├── uv.lock
├── .pre-commit-config.yaml
├── .env.example
├── Makefile
└── README.md
```

### 3.2 Why src/ Layout?

**Benefits:**
1. **Import Protection**: Python won't import from the working directory accidentally
2. **Testing Integrity**: Tests run against the installed package, not loose files
3. **Distribution Cleanliness**: Only package code gets distributed, no test pollution
4. **IDE Support**: Better autocomplete and navigation in modern IDEs

**UV Support:**
```bash
# Always initialize with --package for src/ layout
uv init --package ai-agent-mcp
```

---

## 4) Configuration Management

### 4.1 Type-Safe Configuration with Pydantic Settings

**`src/agent/config/settings.py`:**

```python
"""Type-safe configuration using Pydantic Settings."""
from __future__ import annotations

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
    """Circuit breaker configuration."""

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
    """Feature toggles."""

    enable_hot_reload: bool = True
    enable_metrics: bool = True
    enable_tracing: bool = False


class AgentSettings(BaseSettings):
    """Main application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_nested_delimiter="__",
    )

    # Claude API
    anthropic_api_key: str = Field(..., alias="ANTHROPIC_API_KEY")

    # Services
    services: list[ServiceConfig] = Field(default_factory=list)

    # Runtime configuration
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)

    # Feature flags
    feature_flags: FeatureFlags = Field(default_factory=FeatureFlags)

    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")  # "json" or "console"


# Singleton instance
_settings: AgentSettings | None = None


def get_settings() -> AgentSettings:
    """Get or create settings singleton."""
    global _settings
    if _settings is None:
        _settings = AgentSettings()
    return _settings
```

**Usage:**
```python
from agent.config.settings import get_settings

settings = get_settings()
print(settings.anthropic_api_key)
print(settings.runtime.timeout_ms_default)
```

### 4.2 YAML Configuration

**`src/agent/config/agent.config.yaml`:**

```yaml
services:
  - name: odoo
    base_url: ${ODOO_BASE_URL}
    token: ${ODOO_TOKEN}
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: true

  - name: salesforce
    base_url: ${SF_BASE_URL}
    token: ${SF_TOKEN}
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: false

runtime:
  timeout_ms_default: 8000
  retry:
    attempts: 3
    min_wait_ms: 300
    max_wait_ms: 2500
    exponential_base: 2.0
  circuit_breaker:
    failure_threshold: 5
    success_threshold: 2
    reset_seconds: 30
    half_open_max_calls: 1
  cache:
    enabled: true
    read_ttl_seconds: 15
    max_size: 1000

feature_flags:
  enable_hot_reload: true
  enable_metrics: true
  enable_tracing: false
```

### 4.3 Environment Variables

**`.env.example`:**

```bash
# Claude API
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Odoo MCP Service
ODOO_BASE_URL=https://mcp-odoo.acme.com
ODOO_TOKEN=your_odoo_token_here

# Salesforce MCP Service
SF_BASE_URL=https://mcp-salesforce.acme.com
SF_TOKEN=your_salesforce_token_here

# Runtime Configuration (optional, overrides YAML)
RUNTIME__TIMEOUT_MS_DEFAULT=10000
RUNTIME__RETRY__ATTEMPTS=5

# Feature Flags (optional)
FEATURE_FLAGS__ENABLE_HOT_RELOAD=true
FEATURE_FLAGS__ENABLE_METRICS=true

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

---

## 5) Phase-by-Phase Implementation

### Phase 0: Project Setup & Foundation

**Goal:** Establish project structure, tooling, and development environment

**Requirements:**
- [ ] Initialize UV project with src/ layout
- [ ] Configure pyproject.toml with all dependencies
- [ ] Set up pre-commit hooks (Ruff, mypy)
- [ ] Create directory structure as specified in Section 3.1
- [ ] Add .env.example and .gitignore
- [ ] Create initial README with quick start guide

**Standards:**
- Use `uv init --package` (not flat layout)
- All dependencies must specify minimum versions
- Pre-commit hooks must run on every commit
- README must include one-command setup

**Validation:**
```bash
uv sync
uv run pre-commit run --all-files
uv run pytest --collect-only  # Should find 0 tests (but not error)
```

**Deliverables:**
- Fully configured pyproject.toml
- Working pre-commit hooks
- Complete directory structure
- Developer documentation in README

---

### Phase 1: Core Data Models & Schemas

**Goal:** Define type-safe models for MCP manifests, tools, and runtime data

**Requirements:**
- [ ] Implement `src/agent/config/settings.py` with Pydantic Settings
- [ ] Implement `src/agent/tool_adapter/schemas.py` with core models:
  - `MCPManifest` - Validates manifest structure
  - `ToolSpec` - Individual tool definition
  - `EndpointSpec` - HTTP endpoint configuration
  - `AuthSpec` - Authentication configuration
  - `RateLimitSpec` - Rate limiting parameters
  - `NormalizedResponse` - Standardized response format
  - `NormalizedError` - Standardized error format

**Standards:**
- All models use Pydantic v2 BaseModel
- Field validators for complex validation (URLs, patterns, ranges)
- JSON Schema generation for documentation
- No `any` types; use explicit unions
- Comprehensive docstrings on all models

**Example Implementation:**

```python
"""Core schemas for MCP integration."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


class HTTPMethod(str, Enum):
    """Supported HTTP methods."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"


class AuthType(str, Enum):
    """Supported authentication types."""
    BEARER = "bearer"
    API_KEY = "api_key"


class AuthSpec(BaseModel):
    """Authentication specification."""
    type: AuthType
    header_name: str = "Authorization"


class EndpointSpec(BaseModel):
    """HTTP endpoint specification."""
    method: HTTPMethod
    path: str = Field(..., pattern=r"^/.*")

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        if not v.startswith("/"):
            raise ValueError("Path must start with /")
        return v


class RateLimitSpec(BaseModel):
    """Rate limiting specification."""
    rps: int = Field(..., ge=1, le=1000)
    burst: int = Field(..., ge=1)

    @field_validator("burst")
    @classmethod
    def validate_burst(cls, v: int, info: Any) -> int:
        if "rps" in info.data and v < info.data["rps"]:
            raise ValueError("Burst must be >= rps")
        return v


class DeprecationSpec(BaseModel):
    """Tool deprecation information."""
    sunset: datetime | None = None
    successor: str | None = Field(None, pattern=r"^[a-z_][a-z0-9_.]*$")
    message: str | None = None


class ToolSpec(BaseModel):
    """Individual tool specification from MCP manifest."""

    name: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
    description: str = Field(..., min_length=10, max_length=500)
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    endpoint: EndpointSpec
    auth: AuthSpec = Field(default_factory=lambda: AuthSpec(type=AuthType.BEARER))
    rate_limit: RateLimitSpec | None = None
    timeout_ms: int = Field(default=5000, ge=100, le=60000)
    idempotency: dict[str, str] | None = None
    deprecation: DeprecationSpec | None = None

    @field_validator("input_schema", "output_schema")
    @classmethod
    def validate_json_schema(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate that schemas are valid JSON Schema Draft 7."""
        from jsonschema import Draft7Validator

        try:
            Draft7Validator.check_schema(v)
        except Exception as e:
            raise ValueError(f"Invalid JSON Schema: {e}")
        return v


class MCPManifest(BaseModel):
    """MCP service manifest structure."""

    mcp: Literal["fastmcp", "custom"] = "fastmcp"
    service: str = Field(..., pattern=r"^[a-z_][a-z0-9_]*$")
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    tools: list[ToolSpec]

    @field_validator("tools")
    @classmethod
    def validate_unique_tool_names(cls, v: list[ToolSpec]) -> list[ToolSpec]:
        """Ensure tool names are unique within manifest."""
        names = [tool.name for tool in v]
        if len(names) != len(set(names)):
            raise ValueError("Tool names must be unique within manifest")
        return v


class NormalizedResponse(BaseModel):
    """Standardized successful response format."""

    partial: Literal[False] = False
    data: dict[str, Any]
    meta: dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context: Any) -> None:
        """Add default metadata."""
        if "timestamp" not in self.meta:
            self.meta["timestamp"] = datetime.utcnow().isoformat()


class ErrorCode(str, Enum):
    """Standardized error codes."""
    UPSTREAM_TIMEOUT = "UPSTREAM_TIMEOUT"
    UPSTREAM_5XX = "UPSTREAM_5XX"
    UPSTREAM_4XX = "UPSTREAM_4XX"
    BAD_SCHEMA = "BAD_SCHEMA"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    RATE_LIMITED = "RATE_LIMITED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"


class NormalizedError(BaseModel):
    """Standardized error response format."""

    partial: Literal[True] = True
    code: ErrorCode
    message: str
    hint: str | None = None
    data: None = None
    meta: dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context: Any) -> None:
        """Add default metadata."""
        if "timestamp" not in self.meta:
            self.meta["timestamp"] = datetime.utcnow().isoformat()
```

**Validation:**
```bash
uv run pytest tests/unit/test_schemas.py -v
uv run mypy src/agent/tool_adapter/schemas.py
```

**Test Requirements:**
- Valid manifest parsing
- Invalid manifest rejection (missing fields, wrong types)
- JSON Schema validation (valid/invalid schemas)
- Field validators (URL format, pattern matching, ranges)
- Enum validation
- Unique tool name enforcement

---

### Phase 2: Configuration & Settings Management

**Goal:** Implement robust configuration loading with validation

**Requirements:**
- [ ] Implement settings.py with full Pydantic Settings
- [ ] Create YAML loader with environment variable substitution
- [ ] Add configuration validation on startup
- [ ] Implement settings singleton pattern
- [ ] Add configuration reload mechanism (if hot_reload enabled)

**Standards:**
- Use Pydantic Settings for all configuration
- Environment variables override YAML values
- Fail fast on misconfiguration with clear error messages
- No hardcoded values; everything configurable
- Document all settings with Field descriptions

**Implementation:**

```python
"""Configuration loader with YAML and environment variable support."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .settings import AgentSettings, ServiceConfig


def load_yaml_with_env_substitution(path: Path) -> dict[str, Any]:
    """Load YAML file with environment variable substitution.

    Supports ${VAR_NAME} syntax for environment variables.
    """
    with path.open() as f:
        content = f.read()

    # Simple environment variable substitution
    import re
    pattern = re.compile(r'\$\{([^}]+)\}')

    def replacer(match: re.Match[str]) -> str:
        env_var = match.group(1)
        value = os.getenv(env_var)
        if value is None:
            raise ValueError(f"Environment variable {env_var} not set")
        return value

    content = pattern.sub(replacer, content)
    return yaml.safe_load(content)


def load_settings(config_path: Path | None = None) -> AgentSettings:
    """Load settings from YAML and environment variables.

    Priority (highest to lowest):
    1. Environment variables
    2. YAML configuration file
    3. Default values
    """
    if config_path is None:
        config_path = Path(__file__).parent / "agent.config.yaml"

    try:
        yaml_data = load_yaml_with_env_substitution(config_path)

        # Merge services from YAML
        services = [ServiceConfig(**svc) for svc in yaml_data.get("services", [])]

        # Create settings with YAML data as defaults
        settings = AgentSettings(
            services=services,
            runtime=yaml_data.get("runtime", {}),
            feature_flags=yaml_data.get("feature_flags", {}),
        )

        return settings

    except ValidationError as e:
        print(f"Configuration validation failed:\n{e}")
        raise
    except Exception as e:
        print(f"Failed to load configuration: {e}")
        raise
```

**Validation:**
```bash
uv run pytest tests/unit/test_settings.py -v
```

**Test Requirements:**
- Load valid YAML configuration
- Environment variable substitution
- Environment variables override YAML
- Validation errors for invalid config
- Missing required environment variables caught
- Default values work correctly

---

### Phase 3: Resilient HTTP Client

**Goal:** Build production-grade HTTP client with retry, timeout, circuit breaker, rate limiting

**Requirements:**
- [ ] Implement `src/agent/tool_adapter/caller.py`
- [ ] Retry logic with exponential backoff and jitter (tenacity)
- [ ] Per-tool circuit breaker
- [ ] Per-tool/service rate limiting (aiolimiter)
- [ ] Timeout handling (per-tool and global)
- [ ] Optional response caching for GET requests
- [ ] Request/response logging with structured logs

**Standards:**
- Use `httpx.AsyncClient` with HTTP/2 support
- Retry only idempotent operations (GET, PUT with idempotency key)
- Circuit breaker per `service.tool` key
- Rate limiter respects tool-specific RPS from manifest
- All errors normalized to `NormalizedError` format
- Correlation IDs for request tracing

**Implementation Structure:**

```python
"""Resilient HTTP caller with retry, circuit breaker, rate limiting."""
from __future__ import annotations

import asyncio
from typing import Any
from uuid import uuid4

import httpx
import structlog
from aiolimiter import AsyncLimiter
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .errors import (
    CircuitOpenError,
    NetworkError,
    RateLimitError,
    TimeoutError,
    UpstreamError,
)
from .resilience import CircuitBreaker
from .schemas import (
    ErrorCode,
    HTTPMethod,
    NormalizedError,
    NormalizedResponse,
    ToolSpec,
)

logger = structlog.get_logger(__name__)


class ToolCaller:
    """Resilient HTTP caller for MCP tools."""

    def __init__(
        self,
        service_name: str,
        base_url: str,
        token: str,
        timeout_default: int = 8000,
    ):
        self.service_name = service_name
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout_default = timeout_default

        # Per-tool circuit breakers
        self._breakers: dict[str, CircuitBreaker] = {}

        # Per-tool rate limiters
        self._limiters: dict[str, AsyncLimiter] = {}

        # HTTP client
        self._client = httpx.AsyncClient(
            http2=True,
            timeout=httpx.Timeout(timeout=timeout_default / 1000),
        )

    async def call_tool(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
    ) -> NormalizedResponse | NormalizedError:
        """Execute tool call with full resilience stack."""
        correlation_id = str(uuid4())
        tool_key = f"{self.service_name}.{tool_spec.name}"

        log = logger.bind(
            correlation_id=correlation_id,
            service=self.service_name,
            tool=tool_spec.name,
        )

        # Get or create circuit breaker
        if tool_key not in self._breakers:
            self._breakers[tool_key] = CircuitBreaker(
                failure_threshold=5,
                reset_seconds=30,
            )

        breaker = self._breakers[tool_key]

        # Check circuit breaker
        if not breaker.can_execute():
            log.warning("circuit_breaker_open")
            return NormalizedError(
                code=ErrorCode.CIRCUIT_OPEN,
                message=f"Circuit breaker open for {tool_key}",
                hint="Try again later",
            )

        # Rate limiting
        if tool_spec.rate_limit:
            await self._apply_rate_limit(tool_spec)

        # Execute with retry and timeout
        try:
            response = await self._execute_with_retry(
                tool_spec=tool_spec,
                arguments=arguments,
                correlation_id=correlation_id,
            )

            breaker.record_success()
            return response

        except Exception as e:
            breaker.record_failure()
            log.error("tool_call_failed", error=str(e))
            return self._handle_error(e)

    async def _execute_with_retry(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        correlation_id: str,
    ) -> NormalizedResponse:
        """Execute HTTP call with retry logic."""
        # Determine if operation is idempotent
        is_idempotent = (
            tool_spec.endpoint.method == HTTPMethod.GET
            or tool_spec.idempotency is not None
        )

        if is_idempotent:
            # Retry with exponential backoff
            @retry(
                retry=retry_if_exception_type((httpx.TimeoutException, httpx.HTTPError)),
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=0.3, min=0.3, max=2.5),
                reraise=True,
            )
            async def _call() -> NormalizedResponse:
                return await self._make_http_request(
                    tool_spec, arguments, correlation_id
                )

            return await _call()
        else:
            # No retry for non-idempotent operations
            return await self._make_http_request(
                tool_spec, arguments, correlation_id
            )

    async def _make_http_request(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        correlation_id: str,
    ) -> NormalizedResponse:
        """Make actual HTTP request."""
        url = f"{self.base_url}{tool_spec.endpoint.path}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Correlation-ID": correlation_id,
        }

        # Add idempotency key if configured
        if tool_spec.idempotency:
            idempotency_header = tool_spec.idempotency.get("header", "Idempotency-Key")
            headers[idempotency_header] = correlation_id

        timeout = tool_spec.timeout_ms / 1000

        # Make request based on method
        if tool_spec.endpoint.method == HTTPMethod.GET:
            response = await self._client.get(
                url, params=arguments, headers=headers, timeout=timeout
            )
        else:
            response = await self._client.request(
                method=tool_spec.endpoint.method.value,
                url=url,
                json=arguments,
                headers=headers,
                timeout=timeout,
            )

        response.raise_for_status()

        return NormalizedResponse(
            partial=False,
            data=response.json(),
            meta={
                "latency_ms": response.elapsed.total_seconds() * 1000,
                "status_code": response.status_code,
            },
        )

    async def _apply_rate_limit(self, tool_spec: ToolSpec) -> None:
        """Apply rate limiting before request."""
        if not tool_spec.rate_limit:
            return

        tool_key = f"{self.service_name}.{tool_spec.name}"

        if tool_key not in self._limiters:
            self._limiters[tool_key] = AsyncLimiter(
                max_rate=tool_spec.rate_limit.rps,
                time_period=1.0,
            )

        async with self._limiters[tool_key]:
            pass  # Rate limit applied

    def _handle_error(self, error: Exception) -> NormalizedError:
        """Convert exception to NormalizedError."""
        if isinstance(error, httpx.TimeoutException):
            return NormalizedError(
                code=ErrorCode.UPSTREAM_TIMEOUT,
                message="Request timed out",
                hint="Try again or increase timeout",
            )
        elif isinstance(error, httpx.HTTPStatusError):
            if 500 <= error.response.status_code < 600:
                code = ErrorCode.UPSTREAM_5XX
            else:
                code = ErrorCode.UPSTREAM_4XX

            return NormalizedError(
                code=code,
                message=f"HTTP {error.response.status_code}: {error.response.text}",
                hint="Check request parameters" if code == ErrorCode.UPSTREAM_4XX else "Retry later",
            )
        else:
            return NormalizedError(
                code=ErrorCode.NETWORK_ERROR,
                message=str(error),
                hint="Check network connectivity",
            )

    async def close(self) -> None:
        """Close HTTP client."""
        await self._client.aclose()
```

**Validation:**
```bash
uv run pytest tests/unit/test_caller.py -v
uv run pytest tests/integration/test_resilience.py -v
```

**Test Requirements:**
- Successful HTTP call returns NormalizedResponse
- Timeout errors handled correctly
- 5xx errors trigger retry (for GET)
- Circuit breaker opens after threshold
- Rate limiting prevents excessive calls
- Correlation IDs propagated
- Non-idempotent operations don't retry

---

### Phase 4: Dynamic Tool Registry

**Goal:** Load MCP manifests and build Claude tools dynamically

**Requirements:**
- [ ] Implement `src/agent/tool_adapter/registry.py`
- [ ] Fetch manifests from all enabled services
- [ ] Validate manifests against schema
- [ ] Build Claude SDK tools from ToolSpec
- [ ] Support hot-reload (watch for config changes)
- [ ] Handle versioning (v1/v2 side-by-side)

**Standards:**
- Fetch manifests in parallel (asyncio.gather)
- Cache manifest fetches (TTL from config)
- Validate all schemas before registering tools
- Tool naming convention: `{service}.{tool_name}`
- Log all registration events with structured logs
- Graceful degradation if one service fails

**Implementation:**

```python
"""Dynamic tool registry for MCP services."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog
from claude_agent_sdk import Tool

from .caller import ToolCaller
from .schemas import MCPManifest, ToolSpec
from ..config.settings import AgentSettings, ServiceConfig

logger = structlog.get_logger(__name__)


class ToolRegistry:
    """Dynamic registry for MCP tools."""

    def __init__(self, settings: AgentSettings):
        self.settings = settings
        self._manifests: dict[str, MCPManifest] = {}
        self._callers: dict[str, ToolCaller] = {}
        self._tools: list[Tool] = []

    async def initialize(self) -> None:
        """Load all manifests and build tools."""
        enabled_services = [svc for svc in self.settings.services if svc.enabled]

        logger.info("initializing_registry", service_count=len(enabled_services))

        # Fetch all manifests in parallel
        tasks = [
            self._fetch_manifest(svc) for svc in enabled_services
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        for svc, result in zip(enabled_services, results):
            if isinstance(result, Exception):
                logger.error(
                    "manifest_fetch_failed",
                    service=svc.name,
                    error=str(result),
                )
                continue

            self._manifests[svc.name] = result
            self._callers[svc.name] = ToolCaller(
                service_name=svc.name,
                base_url=str(svc.base_url),
                token=svc.token,
                timeout_default=self.settings.runtime.timeout_ms_default,
            )

            logger.info(
                "manifest_loaded",
                service=svc.name,
                tool_count=len(result.tools),
            )

        # Build Claude tools
        self._build_tools()

    async def _fetch_manifest(self, service: ServiceConfig) -> MCPManifest:
        """Fetch and validate manifest from service."""
        url = f"{service.base_url}{service.manifest_path}"

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                headers={"Authorization": f"Bearer {service.token}"},
                timeout=10.0,
            )
            response.raise_for_status()

            manifest_data = response.json()
            return MCPManifest(**manifest_data)

    def _build_tools(self) -> None:
        """Build Claude SDK tools from manifests."""
        self._tools = []

        for service_name, manifest in self._manifests.items():
            for tool_spec in manifest.tools:
                tool = self._create_claude_tool(service_name, tool_spec)
                self._tools.append(tool)

                logger.debug(
                    "tool_registered",
                    tool_name=f"{service_name}.{tool_spec.name}",
                )

    def _create_claude_tool(self, service_name: str, tool_spec: ToolSpec) -> Tool:
        """Create Claude SDK tool from ToolSpec."""
        caller = self._callers[service_name]

        async def handler(arguments: dict[str, Any]) -> dict[str, Any]:
            """Tool handler that calls MCP service."""
            # Validate input against schema
            from jsonschema import validate, ValidationError

            try:
                validate(instance=arguments, schema=tool_spec.input_schema)
            except ValidationError as e:
                return {
                    "partial": True,
                    "code": "VALIDATION_ERROR",
                    "message": f"Input validation failed: {e.message}",
                    "data": None,
                }

            # Call tool
            result = await caller.call_tool(tool_spec, arguments)

            # Return as dict (Claude SDK expects dict)
            return result.model_dump()

        return Tool(
            name=f"{service_name}.{tool_spec.name}",
            description=tool_spec.description,
            input_schema=tool_spec.input_schema,
            handler=handler,
        )

    def get_tools(self) -> list[Tool]:
        """Get all registered Claude tools."""
        return self._tools

    async def reload(self) -> None:
        """Reload manifests and rebuild tools."""
        logger.info("reloading_registry")
        await self.initialize()

    async def close(self) -> None:
        """Cleanup resources."""
        for caller in self._callers.values():
            await caller.close()
```

**Validation:**
```bash
uv run pytest tests/unit/test_registry.py -v
```

**Test Requirements:**
- Load valid manifest successfully
- Invalid manifest rejected
- Multiple services loaded in parallel
- Tools built with correct names
- Tool handlers validate input
- Failed service doesn't break registry
- Hot reload updates tools

---

### Phase 5: Observability & Structured Logging

**Goal:** Production-ready logging and metrics

**Requirements:**
- [ ] Implement `src/agent/tool_adapter/observability.py`
- [ ] Configure structlog with JSON formatter
- [ ] Add correlation ID context variables
- [ ] Log all tool calls with latency, status, retries
- [ ] Optional metrics exports (Prometheus format)

**Standards:**
- JSON logs for production, console logs for development
- Correlation IDs for request tracing
- Log levels: DEBUG (development), INFO (production)
- Never log secrets or PII
- Metrics: counter(tool_success), counter(tool_error), histogram(latency_ms)

**Implementation:**

```python
"""Observability configuration with structured logging."""
from __future__ import annotations

import logging
from contextvars import ContextVar
from typing import Any

import structlog

# Context variable for correlation ID
correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def configure_logging(log_level: str = "INFO", log_format: str = "json") -> None:
    """Configure structured logging with structlog."""

    # Standard library logging configuration
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, log_level.upper()),
    )

    # Processors for JSON format
    json_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]

    # Processors for console format (development)
    console_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S"),
        structlog.dev.ConsoleRenderer(),
    ]

    processors = json_processors if log_format == "json" else console_processors

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def set_correlation_id(cid: str) -> None:
    """Set correlation ID for current context."""
    correlation_id.set(cid)


def get_correlation_id() -> str:
    """Get correlation ID from current context."""
    return correlation_id.get()
```

**Example Log Output (JSON):**
```json
{
  "ts": "2025-11-08T10:30:15.123Z",
  "level": "info",
  "event": "tool_call_success",
  "correlation_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "service": "odoo",
  "tool": "get_daily_purchase_orders",
  "latency_ms": 184,
  "retries": 0,
  "circuit_state": "closed",
  "status_code": 200
}
```

---

### Phase 6: Agent Integration (Claude SDK)

**Goal:** Wire everything together with Claude Agent SDK

**Requirements:**
- [ ] Implement `src/agent/app.py`
- [ ] Load system prompt from file
- [ ] Initialize registry and build tools
- [ ] Create Claude agent with tools
- [ ] Handle tool use / tool result loop
- [ ] Graceful error handling

**Standards:**
- System prompt must guide tool usage and error handling
- Agent should prefer tools over assumptions
- Partial results handled gracefully
- No raw stack traces exposed to user

**Implementation:**

```python
"""Agent bootstrap using Claude Agent SDK."""
from __future__ import annotations

from pathlib import Path

import structlog
from claude_agent_sdk import Agent
from anthropic import Anthropic

from .config.settings import get_settings
from .tool_adapter.observability import configure_logging
from .tool_adapter.registry import ToolRegistry

logger = structlog.get_logger(__name__)


async def build_agent() -> Agent:
    """Build and configure Claude agent with MCP tools."""

    # Load settings
    settings = get_settings()

    # Configure logging
    configure_logging(
        log_level=settings.log_level,
        log_format=settings.log_format,
    )

    logger.info("building_agent")

    # Initialize tool registry
    registry = ToolRegistry(settings)
    await registry.initialize()

    tools = registry.get_tools()
    logger.info("tools_loaded", tool_count=len(tools))

    # Load system prompt
    prompt_path = Path(__file__).parent / "config" / "prompts" / "system_prompt.txt"
    system_prompt = prompt_path.read_text()

    # Create Anthropic client
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Create agent
    agent = Agent(
        client=client,
        model="claude-sonnet-4-20250514",
        system_prompt=system_prompt,
        tools=tools,
    )

    return agent
```

**System Prompt (`src/agent/config/prompts/system_prompt.txt`):**

```
You are an operations analyst agent that retrieves enterprise data using tools.

Core Rules:
1. ALWAYS prefer tool calls over assumptions or guesses
2. Validate tool inputs carefully; if validation fails, ask for clarification
3. When a tool returns {partial: true}, explain what's missing and proceed with best-effort using available data
4. Keep answers concise with bullet points and clear actions
5. NEVER expose internal URLs, tokens, stack traces, or technical error details to users

Error Handling:
- If CIRCUIT_OPEN: Inform user the service is temporarily unavailable, suggest trying again in 30 seconds
- If UPSTREAM_TIMEOUT: Service is slow, suggest retrying with a smaller time window
- If RATE_LIMITED: Too many requests, wait before retrying
- If VALIDATION_ERROR: Explain which parameters are invalid and provide examples

Output Format:
- Use bullet points for lists
- Bold key metrics
- Include timestamps for time-sensitive data
- Highlight anomalies or important patterns
```

---

### Phase 7: CLI Interface

**Goal:** Command-line interface for testing and local runs

**Requirements:**
- [ ] Implement `src/agent/cli.py` using Typer
- [ ] Commands for common operations
- [ ] Pretty-printed output
- [ ] Error handling with helpful messages

**Implementation:**

```python
"""CLI entrypoint for agent operations."""
from __future__ import annotations

import asyncio

import structlog
import typer

from .app import build_agent
from .config.settings import get_settings

app = typer.Typer(add_completion=False)
logger = structlog.get_logger(__name__)


@app.command()
def summarize_odoo(
    since_hours: int = typer.Option(24, help="Lookback window in hours"),
) -> None:
    """Summarize Odoo purchase orders for the specified time window."""

    async def _run() -> None:
        agent = await build_agent()

        user_message = (
            f"Summarize Odoo purchase orders for the last {since_hours} hours. "
            "Flag any anomalies or patterns."
        )

        logger.info("running_agent", user_message=user_message)

        try:
            result = await agent.run(user_message)
            typer.echo("\n" + "="*80)
            typer.echo(result)
            typer.echo("="*80 + "\n")
        except Exception as e:
            logger.error("agent_run_failed", error=str(e))
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(code=1)

    asyncio.run(_run())


@app.command()
def check_health() -> None:
    """Check health of all configured MCP services."""

    async def _run() -> None:
        settings = get_settings()

        typer.echo(f"Configured services: {len(settings.services)}")
        for svc in settings.services:
            status = "enabled" if svc.enabled else "disabled"
            typer.echo(f"  - {svc.name}: {status} ({svc.base_url})")

    asyncio.run(_run())


if __name__ == "__main__":
    app()
```

**Usage:**
```bash
# Summarize Odoo POs
uv run python -m agent.cli summarize-odoo --since-hours 48

# Check service health
uv run python -m agent.cli check-health
```

---

## 6) Testing Strategy

### 6.1 Testing Standards (CRITICAL)

**All Tests Must:**
- Be atomic and self-contained
- Test a single piece of functionality
- Have imports at the top of the file (NEVER in test bodies)
- NEVER use `@pytest.mark.asyncio` (asyncio_mode = "auto" is set globally)
- Use parameterization for multiple examples of same behavior
- Use separate test functions for different functionality

**pytest.ini Configuration:**

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = [
    "-v",
    "--strict-markers",
    "--tb=short",
    "--cov=src",
    "--cov-report=term-missing",
]
markers = [
    "unit: Unit tests",
    "integration: Integration tests",
    "slow: Slow tests",
]

[tool.coverage.run]
source = ["src"]
omit = ["*/tests/*", "*/__pycache__/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise AssertionError",
    "raise NotImplementedError",
    "if __name__ == .__main__.:",
    "if TYPE_CHECKING:",
]
```

### 6.2 Async Testing with pytest-asyncio

**Fixture Examples:**

```python
"""Shared pytest fixtures."""
from __future__ import annotations

import pytest
import pytest_asyncio
from pathlib import Path

from agent.config.settings import AgentSettings, ServiceConfig
from agent.tool_adapter.schemas import MCPManifest


@pytest.fixture
def mock_settings() -> AgentSettings:
    """Mock settings for testing."""
    return AgentSettings(
        anthropic_api_key="test_key_1234567890",
        services=[
            ServiceConfig(
                name="odoo",
                base_url="https://mock-odoo.test",
                token="test_token",
                enabled=True,
            )
        ],
    )


@pytest_asyncio.fixture
async def http_client():
    """Async HTTP client fixture with cleanup."""
    import httpx

    async with httpx.AsyncClient() as client:
        yield client
    # Cleanup happens automatically


@pytest.fixture
def sample_manifest_data() -> dict:
    """Sample manifest data for tests."""
    return {
        "mcp": "fastmcp",
        "service": "odoo",
        "version": "1.0.0",
        "tools": [
            {
                "name": "get_purchase_orders",
                "description": "Fetch purchase orders within a time window",
                "input_schema": {
                    "$id": "odoo.get_pos.v1",
                    "type": "object",
                    "properties": {
                        "since_hours": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 168,
                        }
                    },
                },
                "output_schema": {
                    "$id": "odoo.po_list.v1",
                    "type": "object",
                    "properties": {
                        "items": {"type": "array"},
                    },
                    "required": ["items"],
                },
                "endpoint": {"method": "GET", "path": "/purchase_orders"},
                "auth": {"type": "bearer"},
                "timeout_ms": 5000,
            }
        ],
    }
```

### 6.3 Contract Tests

**`tests/integration/test_contracts.py`:**

```python
"""Contract tests for MCP manifests."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from agent.tool_adapter.schemas import MCPManifest, ToolSpec


class TestManifestContract:
    """Test manifest schema validation."""

    def test_valid_manifest_parses(self, sample_manifest_data):
        """Valid manifest data should parse successfully."""
        manifest = MCPManifest(**sample_manifest_data)

        assert manifest.service == "odoo"
        assert manifest.version == "1.0.0"
        assert len(manifest.tools) == 1

    def test_missing_required_field_fails(self, sample_manifest_data):
        """Manifest missing required fields should fail validation."""
        del sample_manifest_data["service"]

        with pytest.raises(ValidationError) as exc_info:
            MCPManifest(**sample_manifest_data)

        assert "service" in str(exc_info.value)

    @pytest.mark.parametrize("invalid_version", [
        "1.0",           # Missing patch
        "v1.0.0",        # Has 'v' prefix
        "1.0.0-beta",    # Has pre-release
    ])
    def test_invalid_version_format_fails(
        self, sample_manifest_data, invalid_version
    ):
        """Invalid version formats should fail validation."""
        sample_manifest_data["version"] = invalid_version

        with pytest.raises(ValidationError):
            MCPManifest(**sample_manifest_data)

    def test_duplicate_tool_names_fails(self, sample_manifest_data):
        """Duplicate tool names should fail validation."""
        tool = sample_manifest_data["tools"][0]
        sample_manifest_data["tools"].append(tool.copy())

        with pytest.raises(ValidationError) as exc_info:
            MCPManifest(**sample_manifest_data)

        assert "unique" in str(exc_info.value).lower()

    def test_invalid_json_schema_fails(self, sample_manifest_data):
        """Invalid JSON Schema should fail validation."""
        # Set invalid schema (missing 'type')
        sample_manifest_data["tools"][0]["input_schema"] = {
            "properties": {"foo": {"type": "string"}}
        }

        with pytest.raises(ValidationError):
            MCPManifest(**sample_manifest_data)
```

### 6.4 Resilience Tests

**`tests/integration/test_resilience.py`:**

```python
"""Resilience tests for HTTP caller."""
from __future__ import annotations

import pytest
import respx
from httpx import Response

from agent.tool_adapter.caller import ToolCaller
from agent.tool_adapter.schemas import (
    EndpointSpec,
    ErrorCode,
    HTTPMethod,
    NormalizedError,
    ToolSpec,
)


@pytest.mark.integration
class TestResiliencePatterns:
    """Test retry, circuit breaker, and timeout behavior."""

    @pytest_asyncio.fixture
    async def tool_caller(self):
        """Create ToolCaller instance."""
        caller = ToolCaller(
            service_name="test",
            base_url="https://test.example.com",
            token="test_token",
        )
        yield caller
        await caller.close()

    @pytest.fixture
    def sample_tool_spec(self) -> ToolSpec:
        """Sample tool spec for testing."""
        return ToolSpec(
            name="test_tool",
            description="Test tool for resilience testing",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            endpoint=EndpointSpec(method=HTTPMethod.GET, path="/test"),
            timeout_ms=1000,
        )

    async def test_timeout_returns_error(self, tool_caller, sample_tool_spec):
        """Timeout should return normalized error."""
        with respx.mock:
            # Mock endpoint that times out
            respx.get("https://test.example.com/test").mock(
                side_effect=TimeoutError
            )

            result = await tool_caller.call_tool(sample_tool_spec, {})

            assert isinstance(result, NormalizedError)
            assert result.code == ErrorCode.UPSTREAM_TIMEOUT

    async def test_5xx_error_retries_and_succeeds(
        self, tool_caller, sample_tool_spec
    ):
        """5xx errors should retry and eventually succeed."""
        call_count = 0

        def side_effect(request):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return Response(500, text="Internal Server Error")
            return Response(200, json={"items": []})

        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                side_effect=side_effect
            )

            result = await tool_caller.call_tool(sample_tool_spec, {})

            assert not result.partial
            assert call_count == 3  # Failed twice, succeeded on third

    async def test_circuit_breaker_opens_after_failures(
        self, tool_caller, sample_tool_spec
    ):
        """Circuit breaker should open after threshold failures."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(500)
            )

            # Make requests until circuit opens
            for i in range(6):
                result = await tool_caller.call_tool(sample_tool_spec, {})

                if i < 5:
                    # First 5 should be UPSTREAM_5XX
                    assert result.code == ErrorCode.UPSTREAM_5XX
                else:
                    # 6th should be CIRCUIT_OPEN
                    assert result.code == ErrorCode.CIRCUIT_OPEN
```

### 6.5 Test Coverage Requirements

**Minimum Coverage Standards:**
- Overall coverage: ≥ 90%
- Core modules (schemas, caller, registry): ≥ 95%
- Integration tests for all resilience patterns
- Contract tests for all manifest variations

**Running Tests:**
```bash
# Run all tests with coverage
make test

# Run only unit tests
uv run pytest tests/unit -v

# Run only integration tests
uv run pytest tests/integration -v

# Run specific test file
uv run pytest tests/unit/test_schemas.py -v

# Run with coverage report
uv run pytest --cov=src --cov-report=html
```

---

## 7) CI/CD Pipeline

### 7.1 GitHub Actions Workflow

**`.github/workflows/ci.yml`:**

```yaml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  lint-and-typecheck:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v4
        with:
          version: "latest"

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install dependencies
        run: uv sync

      - name: Run Ruff linter
        run: uv run ruff check src tests

      - name: Run Ruff formatter check
        run: uv run ruff format --check src tests

      - name: Run mypy
        run: uv run mypy src

  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12", "3.13"]

    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v4

      - name: Set up Python ${{ matrix.python-version }}
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}

      - name: Install dependencies
        run: uv sync

      - name: Run tests
        run: uv run pytest -v --cov=src --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          file: ./coverage.xml
          flags: python-${{ matrix.python-version }}

  contract-tests:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install dependencies
        run: uv sync

      - name: Run contract tests
        run: uv run pytest tests/integration/test_contracts.py -v
```

### 7.2 Pre-commit CI

**`.github/workflows/pre-commit.yml`:**

```yaml
name: Pre-commit

on:
  pull_request:
  push:
    branches: [main, develop]

jobs:
  pre-commit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
      - uses: pre-commit/action@v3.0.0
```

---

## 8) Security Standards

### 8.1 Authentication & Authorization

**Requirements:**
- Per-service bearer tokens stored in environment variables
- Tokens NEVER logged or exposed in errors
- Minimum token length: 10 characters
- Optional: mTLS for production deployments

**Token Management:**
```python
# In ToolCaller
def __init__(self, ..., token: str):
    # Validate token length
    if len(token) < 10:
        raise ValueError("Token must be at least 10 characters")

    # Store securely (never log)
    self.token = token
```

**Logging Redaction:**
```python
# In observability.py
def redact_sensitive_data(event_dict):
    """Redact sensitive fields from logs."""
    sensitive_keys = {"token", "password", "api_key", "secret"}

    for key in sensitive_keys:
        if key in event_dict:
            event_dict[key] = "***REDACTED***"

    return event_dict
```

### 8.2 PII Minimization

**Requirements:**
- Only request minimum required fields from MCPs
- Never log user PII (names, emails, addresses)
- Redact PII in error messages
- Document what data is collected and why

### 8.3 Idempotency

**For Unsafe Operations (POST/PUT/DELETE):**
```python
# Add idempotency key header
if tool_spec.idempotency:
    idempotency_header = tool_spec.idempotency.get("header", "Idempotency-Key")
    headers[idempotency_header] = correlation_id  # Use correlation ID
```

### 8.4 Production Security Checklist

- [ ] All tokens from environment variables
- [ ] No secrets in code or logs
- [ ] HTTPS only for all MCP connections
- [ ] Input validation on all user-provided data
- [ ] Output sanitization (no stack traces to users)
- [ ] Rate limiting enforced
- [ ] Circuit breakers prevent abuse
- [ ] Correlation IDs for audit trails
- [ ] Consider mTLS for production
- [ ] Consider IP allowlists for MCP services

---

## 9) Observability Requirements

### 9.1 Structured Logging

**Log Levels:**
- `DEBUG`: Development only, verbose details
- `INFO`: Production, important events (tool calls, errors)
- `WARNING`: Degraded state (circuit open, rate limited)
- `ERROR`: Failures requiring attention

**Required Log Fields:**
- `timestamp`: ISO 8601 format
- `level`: Log level
- `event`: Event name (snake_case)
- `correlation_id`: Request trace ID
- `service`: MCP service name
- `tool`: Tool name
- Additional context fields as needed

**Example:**
```json
{
  "timestamp": "2025-11-08T10:30:15.123Z",
  "level": "info",
  "event": "tool_call_success",
  "correlation_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "service": "odoo",
  "tool": "get_daily_purchase_orders",
  "latency_ms": 184,
  "retries": 0,
  "circuit_state": "closed",
  "status_code": 200
}
```

### 9.2 Metrics (Optional)

**Key Metrics:**
- `tool_calls_total{service, tool, status}` - Counter
- `tool_call_duration_seconds{service, tool}` - Histogram
- `circuit_breaker_state{service, tool, state}` - Gauge
- `rate_limit_hits_total{service, tool}` - Counter

**Prometheus Export (Optional):**
```python
from prometheus_client import Counter, Histogram, Gauge

tool_calls = Counter(
    "tool_calls_total",
    "Total tool calls",
    ["service", "tool", "status"],
)

tool_duration = Histogram(
    "tool_call_duration_seconds",
    "Tool call duration",
    ["service", "tool"],
)
```

---

## 10) Deployment & Rollout

### 10.1 Multi-Stage Docker Build

**`ops/docker/Dockerfile`:**

```dockerfile
# syntax=docker/dockerfile:1

###################
# Build Stage
###################
FROM python:3.11-slim AS builder

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies to virtual environment
RUN uv sync --frozen --no-dev

###################
# Runtime Stage
###################
FROM python:3.11-slim

# Create non-root user
RUN useradd -m -u 1000 agent

# Copy virtual environment from builder
COPY --from=builder --chown=agent:agent /app/.venv /app/.venv

# Copy application code
COPY --chown=agent:agent src /app/src
COPY --chown=agent:agent manifests /app/manifests

# Set environment
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/src"
USER agent

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import sys; sys.exit(0)"

# Entrypoint
ENTRYPOINT ["python", "-m", "agent.cli"]
CMD ["check-health"]
```

**Build and Run:**
```bash
# Build image
docker build -f ops/docker/Dockerfile -t ai-agent:latest .

# Run with environment file
docker run --env-file .env ai-agent:latest summarize-odoo --since-hours 24
```

### 10.2 Rollout Plan

**Phase 1: Development**
- Run against mock MCP manifests
- Test all resilience patterns (timeout, retry, circuit breaker)
- Validate contract tests pass
- Local CLI testing

**Phase 2: Staging**
- Enable read-only tools (GET operations only)
- Deploy to staging environment
- Run against staging MCP services
- Monitor error rates and latency
- Test hot-reload functionality

**Phase 3: Production Canary**
- Deploy to 10% of traffic
- Monitor error budget (target: ≥95% success rate)
- Watch circuit breaker activity
- Collect feedback

**Phase 4: Full Production**
- Gradually increase to 100% traffic
- Add new MCP services by updating config only
- Monitor SLIs: P95 latency ≤6s, success rate ≥95%

### 10.3 Rollback Criteria

**Automatic Rollback if:**
- Error rate >5% for >5 minutes
- P95 latency >10s for >5 minutes
- Circuit breakers open for critical services
- Memory/CPU usage exceeds thresholds

---

## 11) Developer Runbook

### 11.1 Quick Start

```bash
# 1. Clone repository
git clone <repo-url>
cd ai-agent-mcp

# 2. Install UV (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. Set up environment
cp .env.example .env
# Edit .env with your API keys and service URLs

# 4. Install dependencies
uv sync

# 5. Install pre-commit hooks
uv run pre-commit install

# 6. Run tests
make test

# 7. Run CLI
uv run python -m agent.cli check-health
uv run python -m agent.cli summarize-odoo --since-hours 24
```

### 11.2 Makefile Reference

**`Makefile`:**

```makefile
.PHONY: setup install dev-setup test test-fast test-cov lint format typecheck check contracts run clean docker-build docker-run

# Python and UV
PYTHON := python3.11
UV := uv

###################
# Setup
###################

setup:
	$(UV) sync

install:
	$(UV) sync --frozen

dev-setup: setup
	$(UV) run pre-commit install

###################
# Testing
###################

test:
	$(UV) run pytest -v

test-fast:
	$(UV) run pytest -q

test-cov:
	$(UV) run pytest -v --cov=src --cov-report=term-missing --cov-report=html

contracts:
	$(UV) run pytest tests/integration/test_contracts.py -v

test-resilience:
	$(UV) run pytest tests/integration/test_resilience.py -v

###################
# Linting & Formatting
###################

lint:
	$(UV) run ruff check src tests

format:
	$(UV) run ruff format src tests
	$(UV) run ruff check --fix src tests

typecheck:
	$(UV) run mypy src

check: format lint typecheck test

###################
# Running
###################

run:
	$(UV) run python -m agent.cli summarize-odoo --since-hours 24

health:
	$(UV) run python -m agent.cli check-health

###################
# Docker
###################

docker-build:
	docker build -f ops/docker/Dockerfile -t ai-agent:latest .

docker-run:
	docker run --env-file .env ai-agent:latest

###################
# Cleanup
###################

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage .mypy_cache .ruff_cache htmlcov

###################
# Dependencies
###################

deps-update:
	$(UV) sync --upgrade

deps-lock:
	$(UV) lock
```

### 11.3 Common Tasks

**Add a new dependency:**
```bash
uv add <package-name>
```

**Run specific tests:**
```bash
# Unit tests only
uv run pytest tests/unit -v

# Integration tests only
uv run pytest tests/integration -v

# Specific test file
uv run pytest tests/unit/test_schemas.py -v

# Specific test function
uv run pytest tests/unit/test_schemas.py::test_valid_manifest -v
```

**Debug logging:**
```bash
# Set log level to DEBUG
export LOG_LEVEL=DEBUG
export LOG_FORMAT=console  # Human-readable console output

uv run python -m agent.cli summarize-odoo --since-hours 1
```

**Update dependencies:**
```bash
# Update all dependencies
make deps-update

# Lock dependencies without installing
make deps-lock
```

---

## 12) Acceptance Criteria (POC)

**The POC is considered complete when:**

- [ ] All 12 atomic tasks (TASK-001 through TASK-012) implemented
- [ ] Project uses UV package manager with src/ layout
- [ ] Pre-commit hooks (Ruff + mypy) passing
- [ ] Type checking: mypy strict mode passes with no errors
- [ ] Linting: Ruff checks pass with configured rules
- [ ] Test coverage ≥90% overall, ≥95% for core modules
- [ ] All contract tests pass for sample manifests
- [ ] All resilience tests pass (timeout, retry, circuit breaker)
- [ ] Dynamic tool discovery from at least 1 live MCP service
- [ ] Agent can summarize 24h POs with P95 latency ≤6s
- [ ] Circuit breaker protects upstream during faults
- [ ] Add/remove tools via manifest change (no code change)
- [ ] Structured JSON logs with correlation IDs
- [ ] Docker multi-stage build produces <200MB image
- [ ] CLI command runs successfully: `make run`
- [ ] Documentation complete (README, architecture.md, runbook.md)

**Success Metrics:**
- **Latency**: P95 ≤6s for typical queries
- **Reliability**: ≥95% successful runs
- **Maintainability**: New MCP service added in <15 minutes
- **Developer Experience**: One-command setup from clone to running tests

---

## 13) Phase-by-Phase Checklist

### Phase 0: Foundation ✅
- [ ] UV installed and project initialized with `--package`
- [ ] pyproject.toml configured with all dependencies
- [ ] Pre-commit hooks installed and configured
- [ ] Directory structure created
- [ ] .env.example and .gitignore added
- [ ] README with quick start

### Phase 1: Data Models ✅
- [ ] schemas.py implemented with all models
- [ ] settings.py implemented with Pydantic Settings
- [ ] Field validators working
- [ ] JSON Schema validation working
- [ ] Unit tests pass for all models
- [ ] mypy passes with strict mode

### Phase 2: Configuration ✅
- [ ] YAML loader with env substitution
- [ ] Settings singleton pattern
- [ ] Validation on startup
- [ ] Hot-reload mechanism (if enabled)
- [ ] Tests pass for configuration loading

### Phase 3: HTTP Client ✅
- [ ] caller.py implemented
- [ ] Retry logic with exponential backoff
- [ ] Circuit breaker per tool
- [ ] Rate limiting per tool
- [ ] Timeout handling
- [ ] Normalized responses/errors
- [ ] Correlation ID propagation
- [ ] Tests pass for resilience patterns

### Phase 4: Tool Registry ✅
- [ ] registry.py implemented
- [ ] Parallel manifest fetching
- [ ] Manifest validation
- [ ] Claude tool building
- [ ] Hot-reload support
- [ ] Graceful degradation
- [ ] Tests pass for registry operations

### Phase 5: Observability ✅
- [ ] observability.py implemented
- [ ] Structured logging configured
- [ ] Correlation ID context
- [ ] JSON/console format switching
- [ ] Sensitive data redaction
- [ ] Optional metrics (if enabled)

### Phase 6: Agent Integration ✅
- [ ] app.py implemented
- [ ] System prompt loaded
- [ ] Registry initialized
- [ ] Claude agent created
- [ ] Error handling
- [ ] Integration tests pass

### Phase 7: CLI ✅
- [ ] cli.py implemented with Typer
- [ ] summarize-odoo command
- [ ] check-health command
- [ ] Pretty output formatting
- [ ] Error handling
- [ ] CLI tests pass

---

## 14) Standards Summary (Quick Reference)

**Package Management:**
- ✅ UV (not pip/poetry)
- ✅ uv.lock committed to git
- ✅ `uv sync --frozen` in CI

**Project Structure:**
- ✅ src/ layout (not flat)
- ✅ Tests in separate `tests/` directory
- ✅ Manifests in `manifests/` for dev

**Code Quality:**
- ✅ Python ≥3.11
- ✅ Full type annotations (strict mypy)
- ✅ Ruff for linting and formatting
- ✅ Pre-commit hooks enforced
- ✅ No emojis in code/logs/commits

**Testing:**
- ✅ pytest with pytest-asyncio
- ✅ asyncio_mode = "auto" (global)
- ✅ ≥90% coverage overall
- ✅ ≥95% coverage for core modules
- ✅ Imports at top of file
- ✅ Async fixtures for resources

**Configuration:**
- ✅ Pydantic Settings (type-safe)
- ✅ Environment variables override YAML
- ✅ Validation on startup

**Resilience:**
- ✅ Retry with exponential backoff
- ✅ Circuit breaker per tool
- ✅ Rate limiting per tool
- ✅ Timeout per tool
- ✅ Normalized responses/errors

**Security:**
- ✅ Tokens from environment only
- ✅ Never log secrets/PII
- ✅ Input validation
- ✅ Output sanitization

**Observability:**
- ✅ Structured JSON logs
- ✅ Correlation IDs
- ✅ Sensitive data redaction

**CI/CD:**
- ✅ GitHub Actions with UV
- ✅ Multi-stage Docker build
- ✅ Pre-commit CI enforcement

---

## 15) Next Steps After POC

**Phase+1 Enhancements:**
1. **Vector RAG**: Historical PO embeddings for trend analysis
2. **Write Operations**: POST/PUT with explicit risk prompts
3. **Multi-tenant**: Per-user token management
4. **Advanced Metrics**: Prometheus exporter
5. **Distributed Tracing**: OpenTelemetry integration
6. **Schema Evolution**: Automated migration tooling
7. **Cost Tracking**: Per-query cost attribution
8. **Batch Operations**: Multi-tool orchestration

---

## Appendix A: Complete pyproject.toml

```toml
[project]
name = "ai-agent-mcp"
version = "0.1.0"
description = "Production-ready AI Agent with MCP Integration"
authors = [{name = "Your Name", email = "your.email@example.com"}]
readme = "README.md"
requires-python = ">=3.11"
license = {text = "MIT"}

dependencies = [
    "claude-agent-sdk>=0.1.0",
    "anthropic>=0.40.0",
    "httpx[http2]>=0.27.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.7.0",
    "jsonschema>=4.23.0",
    "tenacity>=9.0.0",
    "aiolimiter>=1.2.0",
    "pyyaml>=6.0.2",
    "structlog>=25.0.0",
    "python-dotenv>=1.0.1",
    "typer>=0.15.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3.0",
    "pytest-asyncio>=0.25.0",
    "pytest-cov>=6.0.0",
    "respx>=0.22.0",
    "mypy>=1.13.0",
    "ruff>=0.14.0",
    "pre-commit>=4.0.0",
    "types-pyyaml",
    "inline-snapshot>=0.13.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.uv]
dev-dependencies = [
    "pytest>=8.3.0",
    "pytest-asyncio>=0.25.0",
    "pytest-cov>=6.0.0",
    "respx>=0.22.0",
    "mypy>=1.13.0",
    "ruff>=0.14.0",
    "pre-commit>=4.0.0",
    "types-pyyaml",
    "inline-snapshot>=0.13.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = [
    "-v",
    "--strict-markers",
    "--tb=short",
    "--cov=src",
    "--cov-report=term-missing",
]
markers = [
    "unit: Unit tests",
    "integration: Integration tests",
    "slow: Slow tests",
]

[tool.coverage.run]
source = ["src"]
omit = ["*/tests/*", "*/__pycache__/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise AssertionError",
    "raise NotImplementedError",
    "if __name__ == .__main__.:",
    "if TYPE_CHECKING:",
]

[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_any_generics = false
exclude = ["tests/"]

[[tool.mypy.overrides]]
module = "tenacity.*"
ignore_missing_imports = true

[tool.ruff]
line-length = 88
target-version = "py311"
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E",   # pycodestyle errors
    "F",   # pyflakes
    "I",   # isort
    "N",   # pep8-naming
    "UP",  # pyupgrade
    "B",   # flake8-bugbear
    "A",   # flake8-builtins
    "C4",  # flake8-comprehensions
    "DTZ", # flake8-datetimez
    "EM",  # flake8-errmsg
    "ISC", # flake8-implicit-str-concat
    "PIE", # flake8-pie
    "RSE", # flake8-raise
    "RET", # flake8-return
    "SIM", # flake8-simplify
    "ARG", # flake8-unused-arguments
    "PL",  # pylint
    "TRY", # tryceratops
    "RUF", # ruff-specific rules
]
ignore = [
    "E501",   # line too long (handled by formatter)
    "TRY003", # long messages in exceptions
]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["PLR2004", "S101", "ARG001"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
```

---

## Appendix B: AGENTS.md Integration

**Update `.claude/AGENTS.md` with these standards:**

```markdown
# AI Agent MCP Project Standards

## Required Before Every Commit

Run in sequence:
```bash
make format    # Auto-fix formatting
make lint      # Check code quality
make typecheck # Validate types
make test      # Run full test suite
```

## Technology Stack

- **Package Manager**: UV (10-100x faster than pip/poetry)
- **Project Layout**: src/ layout (industry standard)
- **Linting**: Ruff (consolidates Black, Flake8, isort, and more)
- **Type Checking**: mypy with strict mode
- **Testing**: pytest with pytest-asyncio
- **Configuration**: Pydantic Settings (type-safe)

## Key Commands

```bash
# Setup
uv sync                    # Install dependencies
uv run pre-commit install  # Install hooks

# Development
make format               # Format code
make lint                 # Lint code
make typecheck            # Type check
make test                 # Run tests
make check                # Run all checks

# Running
make run                  # Run CLI
make health               # Check service health

# Docker
make docker-build         # Build image
make docker-run           # Run container
```

## Testing Standards

- Imports at top of file (NEVER in test body)
- NEVER add `@pytest.mark.asyncio` (asyncio_mode = "auto")
- Use pytest fixtures for shared setup
- Async fixtures with `@pytest_asyncio.fixture`
- ≥90% coverage overall, ≥95% for core modules

## Code Standards

- Python ≥3.11 with full type annotations
- No `any` or `unknown` types
- Comprehensive comments for complex logic
- NEVER include emojis in code/logs/commits
- Prioritize readable code over clever solutions
