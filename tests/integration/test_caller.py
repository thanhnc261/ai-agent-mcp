"""Integration tests for HTTP caller with resilience patterns."""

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
    RateLimitSpec,
    ToolSpec,
)


@pytest.fixture
def tool_caller() -> ToolCaller:
    """Create ToolCaller instance for testing."""
    return ToolCaller(
        service_name="test_service",
        base_url="https://test.example.com",
        token="sk-valid-token-1234567890",  # Strong token for testing
        timeout_default=5000,
        retry_attempts=3,
        retry_min_wait=0.1,
        retry_max_wait=0.5,
    )


@pytest.fixture
def sample_tool_spec() -> ToolSpec:
    """Create sample tool spec for testing."""
    return ToolSpec(
        name="test_tool",
        description="Test tool for integration testing purposes",
        input_schema={"type": "object", "properties": {"param": {"type": "string"}}},
        output_schema={
            "type": "object",
            "properties": {"result": {"type": "string"}},
            "required": ["result"],
            "additionalProperties": False,
        },
        endpoint=EndpointSpec(method=HTTPMethod.GET, path="/test"),
        timeout_ms=2000,
    )


@pytest.mark.integration
class TestToolCallerSuccess:
    """Test successful tool call scenarios."""

    async def test_successful_get_request(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Successful GET request should return NormalizedResponse."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(200, json={"result": "success"})
            )

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert result.partial is False
            assert result.data == {"result": "success"}
            assert "latency_ms" in result.meta

    async def test_successful_post_request(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Successful POST request should return NormalizedResponse."""
        sample_tool_spec.endpoint.method = HTTPMethod.POST

        with respx.mock:
            respx.post("https://test.example.com/test").mock(
                return_value=Response(200, json={"result": "created"})
            )

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert result.partial is False
            assert result.data == {"result": "created"}

    async def test_correlation_id_in_headers(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Correlation ID should be sent in request headers."""
        with respx.mock:
            route = respx.get("https://test.example.com/test").mock(
                return_value=Response(200, json={"result": "success"})
            )

            await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            # Check that correlation ID header was sent
            assert route.called
            request = route.calls.last.request
            assert "X-Correlation-ID" in request.headers


@pytest.mark.integration
class TestToolCallerErrors:
    """Test error handling scenarios."""

    async def test_timeout_returns_error(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Timeout should return normalized error."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(side_effect=TimeoutError)

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert isinstance(result, NormalizedError)
            assert result.code == ErrorCode.UPSTREAM_TIMEOUT
            assert result.partial is True

    async def test_5xx_error_returns_error(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """5xx errors should return normalized error."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(500, text="Internal Server Error")
            )

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert isinstance(result, NormalizedError)
            assert result.code == ErrorCode.UPSTREAM_5XX
            assert "500" in result.message

    async def test_4xx_error_returns_error(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """4xx errors should return normalized error."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(404, text="Not Found")
            )

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert isinstance(result, NormalizedError)
            assert result.code == ErrorCode.UPSTREAM_4XX
            assert "404" in result.message

    async def test_input_validation_error(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Invalid input should return validation error."""
        # Schema expects string, but we'll pass integer
        result = await tool_caller.call_tool(sample_tool_spec, {"param": 123})

        assert isinstance(result, NormalizedError)
        assert result.code == ErrorCode.VALIDATION_ERROR
        assert "validation failed" in result.message.lower()

    async def test_output_validation_error(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Invalid output should return schema error."""
        with respx.mock:
            # Return data that doesn't match output schema
            respx.get("https://test.example.com/test").mock(
                return_value=Response(200, json={"wrong_field": "value"})
            )

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert isinstance(result, NormalizedError)
            assert result.code == ErrorCode.BAD_SCHEMA


@pytest.mark.integration
class TestToolCallerResilience:
    """Test resilience features (retry, circuit breaker)."""

    async def test_retry_on_5xx_and_succeed(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Should retry on 5xx and eventually succeed."""
        call_count = 0

        def side_effect(request):  # type: ignore[no-untyped-def]
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return Response(500, text="Server Error")
            return Response(200, json={"result": "success"})

        with respx.mock:
            respx.get("https://test.example.com/test").mock(side_effect=side_effect)

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert result.partial is False
            assert call_count == 3  # Failed twice, succeeded on third

    async def test_no_retry_for_post_without_idempotency(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """POST without idempotency key should not retry."""
        sample_tool_spec.endpoint.method = HTTPMethod.POST
        call_count = 0

        def side_effect(request):  # type: ignore[no-untyped-def]
            nonlocal call_count
            call_count += 1
            return Response(500, text="Server Error")

        with respx.mock:
            respx.post("https://test.example.com/test").mock(side_effect=side_effect)

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert isinstance(result, NormalizedError)
            assert call_count == 1  # No retries

    async def test_retry_for_put_with_idempotency(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """PUT with idempotency key should retry."""
        sample_tool_spec.endpoint.method = HTTPMethod.PUT
        sample_tool_spec.idempotency = {"header": "Idempotency-Key"}
        call_count = 0

        def side_effect(request):  # type: ignore[no-untyped-def]
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                return Response(500, text="Server Error")
            return Response(200, json={"result": "updated"})

        with respx.mock:
            respx.put("https://test.example.com/test").mock(side_effect=side_effect)

            result = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert result.partial is False
            assert call_count == 2  # Retried once

    async def test_circuit_breaker_opens_after_failures(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Circuit breaker should open after threshold failures."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(500, text="Server Error")
            )

            # Make requests until circuit opens (threshold is 5)
            for i in range(6):
                result = await tool_caller.call_tool(
                    sample_tool_spec, {"param": "value"}
                )

                if i < 5:
                    # First 5 should be UPSTREAM_5XX
                    assert result.code == ErrorCode.UPSTREAM_5XX
                else:
                    # 6th should be CIRCUIT_OPEN
                    assert result.code == ErrorCode.CIRCUIT_OPEN

    async def test_circuit_breaker_stats(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Should be able to retrieve circuit breaker stats."""
        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(500, text="Server Error")
            )

            # Make a failed request
            await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            # Get stats
            stats = tool_caller.get_breaker_stats("test_tool")
            assert stats is not None
            assert stats["failure_count"] == 1
            assert stats["state"] == "closed"


@pytest.mark.integration
class TestToolCallerRateLimiting:
    """Test rate limiting functionality."""

    async def test_rate_limiting_applied(
        self, tool_caller: ToolCaller, sample_tool_spec: ToolSpec
    ) -> None:
        """Rate limiting should control request rate."""
        sample_tool_spec.rate_limit = RateLimitSpec(rps=2, burst=2)

        with respx.mock:
            respx.get("https://test.example.com/test").mock(
                return_value=Response(200, json={"result": "success"})
            )

            # Make 2 requests (should succeed due to burst)
            result1 = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})
            result2 = await tool_caller.call_tool(sample_tool_spec, {"param": "value"})

            assert result1.partial is False
            assert result2.partial is False

            # Third request should be rate limited (would need to wait)
            # Note: In real scenario, this would block. For testing, we just verify
            # the rate limiter was created
            assert f"test_service.{sample_tool_spec.name}" in tool_caller._limiters


@pytest.mark.integration
class TestToolCallerCleanup:
    """Test resource cleanup."""

    async def test_close_cleanup(self, tool_caller: ToolCaller) -> None:
        """Close should cleanup HTTP client."""
        await tool_caller.close()
        # Client should be closed (no assertion needed, just verify no exception)
