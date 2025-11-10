"""Unit tests for schemas module."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from agent.tool_adapter.schemas import (
    AuthSpec,
    AuthType,
    DeprecationSpec,
    EndpointSpec,
    ErrorCode,
    HTTPMethod,
    MCPManifest,
    NormalizedError,
    NormalizedResponse,
    RateLimitSpec,
    ToolSpec,
)


class TestHTTPMethod:
    """Test HTTPMethod enum."""

    def test_valid_methods(self) -> None:
        """Valid HTTP methods should be accepted."""
        assert HTTPMethod.GET == "GET"
        assert HTTPMethod.POST == "POST"
        assert HTTPMethod.PUT == "PUT"
        assert HTTPMethod.DELETE == "DELETE"


class TestAuthSpec:
    """Test AuthSpec model."""

    def test_default_bearer_auth(self) -> None:
        """Default auth should be bearer with Authorization header."""
        auth = AuthSpec(type=AuthType.BEARER)
        assert auth.type == AuthType.BEARER
        assert auth.header_name == "Authorization"

    def test_custom_header_name(self) -> None:
        """Custom auth header should be accepted."""
        auth = AuthSpec(type=AuthType.API_KEY, header_name="X-API-Key")
        assert auth.header_name == "X-API-Key"


class TestEndpointSpec:
    """Test EndpointSpec model."""

    def test_valid_endpoint(self) -> None:
        """Valid endpoint should parse correctly."""
        endpoint = EndpointSpec(method=HTTPMethod.GET, path="/api/test")
        assert endpoint.method == HTTPMethod.GET
        assert endpoint.path == "/api/test"

    def test_path_must_start_with_slash(self) -> None:
        """Path not starting with / should fail validation."""
        with pytest.raises(ValidationError):
            EndpointSpec(method=HTTPMethod.GET, path="api/test")


class TestRateLimitSpec:
    """Test RateLimitSpec model."""

    def test_valid_rate_limit(self) -> None:
        """Valid rate limit configuration should be accepted."""
        rate_limit = RateLimitSpec(rps=10, burst=20)
        assert rate_limit.rps == 10
        assert rate_limit.burst == 20

    def test_burst_must_be_gte_rps(self) -> None:
        """Burst must be greater than or equal to RPS."""
        with pytest.raises(ValidationError) as exc_info:
            RateLimitSpec(rps=10, burst=5)

        assert "Burst must be >= rps" in str(exc_info.value)

    @pytest.mark.parametrize(
        "rps,burst",
        [
            (0, 10),  # RPS too low
            (1001, 1001),  # RPS too high
            (10, 0),  # Burst too low
        ],
    )
    def test_invalid_ranges(self, rps: int, burst: int) -> None:
        """Values outside valid ranges should fail."""
        with pytest.raises(ValidationError):
            RateLimitSpec(rps=rps, burst=burst)


class TestToolSpec:
    """Test ToolSpec model."""

    def test_valid_tool_spec(self, sample_tool_spec_data: dict) -> None:
        """Valid tool spec should parse correctly."""
        tool = ToolSpec(**sample_tool_spec_data)
        assert tool.name == "test_tool"
        assert tool.timeout_ms == 1000

    def test_invalid_tool_name_pattern(self, sample_tool_spec_data: dict) -> None:
        """Tool name must match pattern (lowercase, underscores)."""
        sample_tool_spec_data["name"] = "TestTool"  # Capital letters not allowed

        with pytest.raises(ValidationError):
            ToolSpec(**sample_tool_spec_data)

    def test_description_length_validation(self, sample_tool_spec_data: dict) -> None:
        """Description must be between 10 and 500 characters."""
        # Too short
        sample_tool_spec_data["description"] = "Too short"
        with pytest.raises(ValidationError):
            ToolSpec(**sample_tool_spec_data)

        # Too long
        sample_tool_spec_data["description"] = "x" * 501
        with pytest.raises(ValidationError):
            ToolSpec(**sample_tool_spec_data)

    def test_invalid_json_schema(self, sample_tool_spec_data: dict) -> None:
        """Invalid JSON Schema should fail validation."""
        sample_tool_spec_data["input_schema"] = {
            "type": "invalid_type"  # Not a valid JSON Schema type
        }

        with pytest.raises(ValidationError) as exc_info:
            ToolSpec(**sample_tool_spec_data)

        assert "Invalid JSON Schema" in str(exc_info.value)

    def test_default_auth_is_bearer(self, sample_tool_spec_data: dict) -> None:
        """Default auth type should be bearer."""
        tool = ToolSpec(**sample_tool_spec_data)
        assert tool.auth.type == AuthType.BEARER

    @pytest.mark.parametrize("timeout", [50, 70000])
    def test_timeout_range_validation(
        self, sample_tool_spec_data: dict, timeout: int
    ) -> None:
        """Timeout must be between 100 and 60000 ms."""
        sample_tool_spec_data["timeout_ms"] = timeout

        with pytest.raises(ValidationError):
            ToolSpec(**sample_tool_spec_data)


class TestMCPManifest:
    """Test MCPManifest model."""

    def test_valid_manifest(self, sample_manifest_data: dict) -> None:
        """Valid manifest should parse correctly."""
        manifest = MCPManifest(**sample_manifest_data)

        assert manifest.service == "odoo"
        assert manifest.version == "1.0.0"
        assert len(manifest.tools) == 1

    def test_missing_required_fields(self, sample_manifest_data: dict) -> None:
        """Missing required fields should fail validation."""
        del sample_manifest_data["service"]

        with pytest.raises(ValidationError) as exc_info:
            MCPManifest(**sample_manifest_data)

        assert "service" in str(exc_info.value)

    @pytest.mark.parametrize(
        "invalid_version",
        [
            "1.0",  # Missing patch
            "v1.0.0",  # Has 'v' prefix
            "1.0.0-beta",  # Has pre-release
            "1.0.0.0",  # Too many parts
        ],
    )
    def test_invalid_version_format(
        self, sample_manifest_data: dict, invalid_version: str
    ) -> None:
        """Version must match semver pattern (X.Y.Z)."""
        sample_manifest_data["version"] = invalid_version

        with pytest.raises(ValidationError):
            MCPManifest(**sample_manifest_data)

    def test_duplicate_tool_names_fails(self, sample_manifest_data: dict) -> None:
        """Duplicate tool names should fail validation."""
        tool = sample_manifest_data["tools"][0]
        sample_manifest_data["tools"].append(tool.copy())

        with pytest.raises(ValidationError) as exc_info:
            MCPManifest(**sample_manifest_data)

        assert "unique" in str(exc_info.value).lower()

    def test_invalid_service_name_pattern(self, sample_manifest_data: dict) -> None:
        """Service name must match pattern (lowercase, underscores)."""
        sample_manifest_data["service"] = "Odoo-Service"

        with pytest.raises(ValidationError):
            MCPManifest(**sample_manifest_data)


class TestNormalizedResponse:
    """Test NormalizedResponse model."""

    def test_valid_response(self) -> None:
        """Valid response should be created correctly."""
        response = NormalizedResponse(data={"result": "success"})

        assert response.partial is False
        assert response.data == {"result": "success"}
        assert "timestamp" in response.meta

    def test_custom_metadata(self) -> None:
        """Custom metadata should be preserved."""
        response = NormalizedResponse(
            data={"result": "success"}, meta={"latency_ms": 123}
        )

        assert response.meta["latency_ms"] == 123
        assert "timestamp" in response.meta


class TestNormalizedError:
    """Test NormalizedError model."""

    def test_valid_error(self) -> None:
        """Valid error should be created correctly."""
        error = NormalizedError(
            code=ErrorCode.UPSTREAM_TIMEOUT, message="Request timed out"
        )

        assert error.partial is True
        assert error.code == ErrorCode.UPSTREAM_TIMEOUT
        assert error.data is None
        assert "timestamp" in error.meta

    def test_error_with_hint(self) -> None:
        """Error with hint should include hint field."""
        error = NormalizedError(
            code=ErrorCode.VALIDATION_ERROR,
            message="Invalid input",
            hint="Check parameter format",
        )

        assert error.hint == "Check parameter format"

    def test_all_error_codes(self) -> None:
        """All error codes should be valid."""
        codes = [
            ErrorCode.UPSTREAM_TIMEOUT,
            ErrorCode.UPSTREAM_5XX,
            ErrorCode.UPSTREAM_4XX,
            ErrorCode.BAD_SCHEMA,
            ErrorCode.CIRCUIT_OPEN,
            ErrorCode.RATE_LIMITED,
            ErrorCode.VALIDATION_ERROR,
            ErrorCode.NETWORK_ERROR,
        ]

        for code in codes:
            error = NormalizedError(code=code, message="Test error")
            assert error.code == code


class TestDeprecationSpec:
    """Test DeprecationSpec model."""

    def test_valid_deprecation(self) -> None:
        """Valid deprecation spec should be accepted."""
        deprecation = DeprecationSpec(
            successor="new_tool_v2", message="Use new_tool_v2 instead"
        )

        assert deprecation.successor == "new_tool_v2"
        assert deprecation.message == "Use new_tool_v2 instead"

    def test_invalid_successor_pattern(self) -> None:
        """Successor must match tool name pattern."""
        with pytest.raises(ValidationError):
            DeprecationSpec(successor="Invalid-Tool-Name")
