"""Resilient HTTP caller for MCP tool execution.

This module provides:
- Retry logic with exponential backoff and jitter
- Circuit breaker pattern for fault tolerance
- Per-tool rate limiting
- Request timeout handling
- Input/output validation
- Normalized response/error formats
"""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import uuid4

import httpx
import structlog
from aiolimiter import AsyncLimiter
from jsonschema import validate as js_validate
from jsonschema.exceptions import ValidationError as JSONSchemaValidationError
from tenacity import (
    AsyncRetrying,
    RetryError,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .cache import ResponseCache
from .errors import CircuitOpenError, RateLimitError, ValidationError
from .observability import bind_correlation_id, clear_correlation_id
from .resilience import CircuitBreaker
from .schemas import (
    ErrorCode,
    HTTPMethod,
    NormalizedError,
    NormalizedResponse,
    ToolSpec,
)
from .security import validate_https_url, validate_token

logger = structlog.get_logger(__name__)


class ToolCaller:
    """Resilient HTTP caller for MCP tool execution.

    Provides production-grade reliability features:
    - Automatic retries with exponential backoff
    - Circuit breaker to prevent cascading failures
    - Rate limiting per tool/service
    - Configurable timeouts
    - Request/response validation
    - Structured logging with correlation IDs

    Example:
        caller = ToolCaller(
            service_name="odoo",
            base_url="https://mcp-odoo.example.com",
            token="secret_token",
            timeout_default=8000,
        )

        result = await caller.call_tool(tool_spec, {"since_hours": 24})
    """

    def __init__(
        self,
        service_name: str,
        base_url: str,
        token: str,
        timeout_default: int = 8000,
        retry_attempts: int = 3,
        retry_min_wait: float = 0.3,
        retry_max_wait: float = 2.5,
        cache_enabled: bool = True,
        cache_ttl: int = 60,
    ) -> None:
        """Initialize tool caller.

        Args:
            service_name: Name of MCP service
            base_url: Base URL of MCP service
            token: Authentication token
            timeout_default: Default timeout in milliseconds
            retry_attempts: Number of retry attempts
            retry_min_wait: Minimum wait between retries (seconds)
            retry_max_wait: Maximum wait between retries (seconds)
            cache_enabled: Enable caching for GET requests
            cache_ttl: Cache TTL in seconds
        """
        # Security: Validate token strength
        validate_token(token)

        # Security: Enforce HTTPS for production
        validate_https_url(base_url)

        self.service_name = service_name
        self.base_url = base_url.rstrip("/")
        self.token = token  # Stored securely, never logged
        self.timeout_default = timeout_default
        self.retry_attempts = retry_attempts
        self.retry_min_wait = retry_min_wait
        self.retry_max_wait = retry_max_wait
        self.cache_enabled = cache_enabled

        # Per-tool circuit breakers
        self._breakers: dict[str, CircuitBreaker] = {}

        # Per-tool rate limiters
        self._limiters: dict[str, AsyncLimiter] = {}

        # Response cache (only for GET requests)
        self._cache = ResponseCache(ttl_seconds=cache_ttl) if cache_enabled else None

        # HTTP client with HTTP/2 support
        self._client = httpx.AsyncClient(
            http2=True,
            timeout=httpx.Timeout(timeout=timeout_default / 1000),
            follow_redirects=True,
        )

    async def call_tool(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
    ) -> NormalizedResponse | NormalizedError:
        """Execute tool call with full resilience stack.

        Args:
            tool_spec: Tool specification from manifest
            arguments: Tool input parameters

        Returns:
            NormalizedResponse on success, NormalizedError on failure
        """
        # Generate correlation ID for request tracing
        correlation_id = str(uuid4())
        tool_key = f"{self.service_name}.{tool_spec.name}"

        # Bind correlation ID to logging context
        bind_correlation_id(correlation_id)

        log = logger.bind(
            correlation_id=correlation_id,
            service=self.service_name,
            tool=tool_spec.name,
        )

        try:
            # Check cache for GET requests
            if self._cache and tool_spec.endpoint.method == HTTPMethod.GET:
                cached = self._cache.get(tool_key, arguments)
                if cached is not None:
                    log.info("cache_hit", cache_size=self._cache.size())
                    # Cache stores NormalizedResponse | NormalizedError
                    return cached  # type: ignore[no-any-return]

            # Validate input against schema
            try:
                js_validate(instance=arguments, schema=tool_spec.input_schema)
            except JSONSchemaValidationError as e:
                log.warning("input_validation_failed", error=str(e))
                return NormalizedError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Input validation failed: {e.message}",
                    hint="Check parameter types and required fields",
                    meta={"schema_path": e.json_path},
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
                log.warning("circuit_breaker_open", state=breaker.state)
                return NormalizedError(
                    code=ErrorCode.CIRCUIT_OPEN,
                    message=f"Circuit breaker open for {tool_key}",
                    hint="Service is temporarily unavailable, try again later",
                )

            # Apply rate limiting
            if tool_spec.rate_limit:
                await self._apply_rate_limit(tool_spec)

            # Execute with retry and timeout
            start_time = asyncio.get_event_loop().time()

            try:
                response = await self._execute_with_retry(
                    tool_spec=tool_spec,
                    arguments=arguments,
                    correlation_id=correlation_id,
                )

                breaker.record_success()

                elapsed_ms = (asyncio.get_event_loop().time() - start_time) * 1000
                log.info(
                    "tool_call_success",
                    latency_ms=int(elapsed_ms),
                    circuit_state=breaker.state.value,
                )

                # Cache successful GET responses
                if (
                    self._cache
                    and tool_spec.endpoint.method == HTTPMethod.GET
                    and isinstance(response, NormalizedResponse)
                ):
                    self._cache.set(tool_key, arguments, response)
                    log.debug("response_cached", cache_size=self._cache.size())

                return response

            except Exception as e:
                breaker.record_failure()
                elapsed_ms = (asyncio.get_event_loop().time() - start_time) * 1000

                log.error(
                    "tool_call_failed",
                    error=str(e),
                    error_type=type(e).__name__,
                    latency_ms=int(elapsed_ms),
                    circuit_state=breaker.state.value,
                )

                return self._handle_error(e)

        finally:
            # Clear correlation ID from context
            clear_correlation_id()

    async def _execute_with_retry(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        correlation_id: str,
    ) -> NormalizedResponse:
        """Execute HTTP call with retry logic.

        Retries only for idempotent operations (GET, PUT with idempotency key).

        Args:
            tool_spec: Tool specification
            arguments: Tool arguments
            correlation_id: Request correlation ID

        Returns:
            NormalizedResponse on success

        Raises:
            Exception: On failure after all retries exhausted
        """
        # Determine if operation is idempotent
        is_idempotent = (
            tool_spec.endpoint.method == HTTPMethod.GET
            or tool_spec.idempotency is not None
        )

        if is_idempotent:
            # Retry with exponential backoff for idempotent operations
            try:
                async for attempt in AsyncRetrying(
                    retry=retry_if_exception_type(
                        (httpx.TimeoutException, httpx.HTTPStatusError)
                    ),
                    stop=stop_after_attempt(self.retry_attempts),
                    wait=wait_exponential(
                        multiplier=self.retry_min_wait,
                        min=self.retry_min_wait,
                        max=self.retry_max_wait,
                    ),
                    reraise=True,
                ):
                    with attempt:
                        return await self._make_http_request(
                            tool_spec, arguments, correlation_id
                        )
            except RetryError as e:
                # Re-raise the original exception
                exc = e.last_attempt.exception()
                if exc is not None:
                    raise exc from e
                raise
        # No retry for non-idempotent operations
        return await self._make_http_request(tool_spec, arguments, correlation_id)

    async def _make_http_request(
        self,
        tool_spec: ToolSpec,
        arguments: dict[str, Any],
        correlation_id: str,
    ) -> NormalizedResponse:
        """Make actual HTTP request to MCP service.

        Args:
            tool_spec: Tool specification
            arguments: Tool arguments
            correlation_id: Request correlation ID

        Returns:
            NormalizedResponse with validated data

        Raises:
            httpx.HTTPStatusError: On HTTP error status
            httpx.TimeoutException: On timeout
        """
        url = f"{self.base_url}{tool_spec.endpoint.path}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Correlation-ID": correlation_id,
        }

        # Add idempotency key if configured
        if tool_spec.idempotency:
            idempotency_header = tool_spec.idempotency.get("header", "Idempotency-Key")
            headers[idempotency_header] = correlation_id

        # Calculate timeout
        timeout_seconds = tool_spec.timeout_ms / 1000

        # Make request based on HTTP method
        if tool_spec.endpoint.method == HTTPMethod.GET:
            response = await self._client.get(
                url, params=arguments, headers=headers, timeout=timeout_seconds
            )
        elif tool_spec.endpoint.method == HTTPMethod.POST:
            response = await self._client.post(
                url, json=arguments, headers=headers, timeout=timeout_seconds
            )
        elif tool_spec.endpoint.method == HTTPMethod.PUT:
            response = await self._client.put(
                url, json=arguments, headers=headers, timeout=timeout_seconds
            )
        elif tool_spec.endpoint.method == HTTPMethod.DELETE:
            response = await self._client.delete(
                url, params=arguments, headers=headers, timeout=timeout_seconds
            )
        else:
            msg = f"Unsupported HTTP method: {tool_spec.endpoint.method}"
            raise ValueError(msg)

        response.raise_for_status()

        # Parse and validate response
        response_data = response.json()

        # Validate against output schema
        try:
            js_validate(instance=response_data, schema=tool_spec.output_schema)
        except JSONSchemaValidationError as e:
            logger.warning(
                "output_validation_failed",
                error=str(e),
                schema_path=e.json_path,
            )
            # Raise exception to be caught by caller
            msg = f"Output validation failed: {e.message}"
            raise ValidationError(msg) from e

        return NormalizedResponse(
            partial=False,
            data=response_data,
            meta={
                "latency_ms": int(response.elapsed.total_seconds() * 1000),
                "status_code": response.status_code,
                "from_cache": False,
            },
        )

    async def _apply_rate_limit(self, tool_spec: ToolSpec) -> None:
        """Apply rate limiting before request.

        Args:
            tool_spec: Tool specification with rate limit config

        Raises:
            RateLimitError: If rate limit would be exceeded
        """
        if not tool_spec.rate_limit:
            return

        tool_key = f"{self.service_name}.{tool_spec.name}"

        if tool_key not in self._limiters:
            self._limiters[tool_key] = AsyncLimiter(
                max_rate=tool_spec.rate_limit.rps,
                time_period=1.0,
            )

        limiter = self._limiters[tool_key]

        # Acquire rate limit slot (blocks if needed)
        try:
            async with limiter:
                pass  # Rate limit applied
        except Exception as e:
            raise RateLimitError(f"Rate limit exceeded for {tool_key}") from e

    def _handle_error(self, error: Exception) -> NormalizedError:
        """Convert exception to NormalizedError.

        Args:
            error: Exception that occurred

        Returns:
            NormalizedError with appropriate code and message
        """
        # Handle both httpx.TimeoutException and builtin TimeoutError
        if isinstance(error, (httpx.TimeoutException, TimeoutError)):
            return NormalizedError(
                code=ErrorCode.UPSTREAM_TIMEOUT,
                message="Request timed out",
                hint="Try again with a smaller time window or increase timeout",
            )
        if isinstance(error, httpx.HTTPStatusError):
            if 500 <= error.response.status_code < 600:
                code = ErrorCode.UPSTREAM_5XX
                hint = "Upstream service error, retry later"
            else:
                code = ErrorCode.UPSTREAM_4XX
                hint = "Check request parameters and authentication"

            return NormalizedError(
                code=code,
                message=f"HTTP {error.response.status_code}: {error.response.text[:200]}",
                hint=hint,
                meta={"status_code": error.response.status_code},
            )
        if isinstance(error, CircuitOpenError):
            return NormalizedError(
                code=ErrorCode.CIRCUIT_OPEN,
                message=str(error),
                hint="Service temporarily unavailable",
            )
        if isinstance(error, RateLimitError):
            return NormalizedError(
                code=ErrorCode.RATE_LIMITED,
                message=str(error),
                hint="Too many requests, slow down",
            )
        if isinstance(error, ValidationError):
            return NormalizedError(
                code=ErrorCode.BAD_SCHEMA,
                message=str(error),
                hint="Response from service doesn't match expected schema",
            )
        return NormalizedError(
            code=ErrorCode.NETWORK_ERROR,
            message=f"Network error: {error!s}",
            hint="Check network connectivity",
        )

    async def close(self) -> None:
        """Close HTTP client and cleanup resources."""
        await self._client.aclose()

    def get_breaker_stats(self, tool_name: str) -> dict[str, Any] | None:
        """Get circuit breaker statistics for a tool.

        Args:
            tool_name: Name of the tool

        Returns:
            Circuit breaker stats or None if breaker doesn't exist
        """
        tool_key = f"{self.service_name}.{tool_name}"
        breaker = self._breakers.get(tool_key)
        return breaker.get_stats() if breaker else None
