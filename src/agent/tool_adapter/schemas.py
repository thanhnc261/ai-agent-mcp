"""Core schemas for MCP integration.

This module defines Pydantic models for:
- MCP manifest structure and validation
- Tool specifications with JSON Schema validation
- Normalized response and error formats
- Configuration models for endpoints, auth, rate limiting
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class HTTPMethod(str, Enum):
    """Supported HTTP methods for tool endpoints."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"


class AuthType(str, Enum):
    """Supported authentication types."""

    BEARER = "bearer"
    API_KEY = "api_key"


class AuthSpec(BaseModel):
    """Authentication specification for tool endpoints."""

    type: AuthType
    header_name: str = "Authorization"


class EndpointSpec(BaseModel):
    """HTTP endpoint specification for tool calls."""

    method: HTTPMethod
    path: str = Field(..., pattern=r"^/.*")

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        """Ensure path starts with forward slash."""
        if not v.startswith("/"):
            raise ValueError("Path must start with /")
        return v


class RateLimitSpec(BaseModel):
    """Rate limiting specification for tool calls."""

    rps: int = Field(..., ge=1, le=1000, description="Requests per second")
    burst: int = Field(..., ge=1, description="Burst capacity")

    @field_validator("burst")
    @classmethod
    def validate_burst(cls, v: int, info: Any) -> int:
        """Ensure burst is at least equal to RPS."""
        if "rps" in info.data and v < info.data["rps"]:
            raise ValueError("Burst must be >= rps")
        return v


class DeprecationSpec(BaseModel):
    """Tool deprecation information for versioning."""

    sunset: datetime | None = None
    successor: str | None = Field(None, pattern=r"^[a-z_][a-z0-9_.]*$")
    message: str | None = None


class ToolSpec(BaseModel):
    """Individual tool specification from MCP manifest.

    Defines a single tool with its input/output schemas, endpoint,
    authentication, and operational parameters like timeout and rate limiting.
    """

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
            raise ValueError(f"Invalid JSON Schema: {e}") from e
        return v


class MCPManifest(BaseModel):
    """MCP service manifest structure.

    Represents the complete manifest served by an MCP service,
    containing metadata and a list of available tools.
    """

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
    """Standardized successful response format from tool calls."""

    partial: Literal[False] = False
    data: dict[str, Any]
    meta: dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context: Any) -> None:
        """Add default metadata like timestamp."""
        if "timestamp" not in self.meta:
            self.meta["timestamp"] = datetime.utcnow().isoformat()


class ErrorCode(str, Enum):
    """Standardized error codes for tool call failures."""

    UPSTREAM_TIMEOUT = "UPSTREAM_TIMEOUT"
    UPSTREAM_5XX = "UPSTREAM_5XX"
    UPSTREAM_4XX = "UPSTREAM_4XX"
    BAD_SCHEMA = "BAD_SCHEMA"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    RATE_LIMITED = "RATE_LIMITED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"


class NormalizedError(BaseModel):
    """Standardized error response format from tool calls."""

    partial: Literal[True] = True
    code: ErrorCode
    message: str
    hint: str | None = None
    data: None = None
    meta: dict[str, Any] = Field(default_factory=dict)

    def model_post_init(self, __context: Any) -> None:
        """Add default metadata like timestamp."""
        if "timestamp" not in self.meta:
            self.meta["timestamp"] = datetime.utcnow().isoformat()
