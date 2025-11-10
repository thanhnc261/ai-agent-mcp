"""Unit tests for resilience module (circuit breaker)."""

from __future__ import annotations

import time

import pytest

from agent.tool_adapter.resilience import CircuitBreaker, CircuitState


class TestCircuitBreaker:
    """Test CircuitBreaker class."""

    def test_initial_state_is_closed(self) -> None:
        """Circuit breaker should start in CLOSED state."""
        breaker = CircuitBreaker()
        assert breaker.state == CircuitState.CLOSED
        assert breaker.can_execute() is True

    def test_opens_after_failure_threshold(self) -> None:
        """Circuit should open after reaching failure threshold."""
        breaker = CircuitBreaker(failure_threshold=3)

        # Record failures up to threshold
        for _ in range(3):
            assert breaker.state == CircuitState.CLOSED
            breaker.record_failure()

        # Circuit should now be open
        assert breaker.state == CircuitState.OPEN
        assert breaker.can_execute() is False

    def test_success_resets_failure_count(self) -> None:
        """Success should reset failure counter in CLOSED state."""
        breaker = CircuitBreaker(failure_threshold=3)

        # Record some failures
        breaker.record_failure()
        breaker.record_failure()

        # Record success
        breaker.record_success()

        # Should still be closed and counter reset
        assert breaker.state == CircuitState.CLOSED

        # Need 3 more failures to open
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitState.CLOSED

        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

    def test_transitions_to_half_open_after_timeout(self) -> None:
        """Circuit should transition to HALF_OPEN after reset timeout."""
        breaker = CircuitBreaker(failure_threshold=2, reset_seconds=0.1)

        # Open the circuit
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

        # Should still be open immediately
        assert breaker.can_execute() is False

        # Wait for reset timeout
        time.sleep(0.15)

        # Should transition to HALF_OPEN
        assert breaker.can_execute() is True
        assert breaker.state == CircuitState.HALF_OPEN

    def test_half_open_closes_on_success(self) -> None:
        """HALF_OPEN should close after success threshold."""
        breaker = CircuitBreaker(
            failure_threshold=2, success_threshold=2, reset_seconds=0.1
        )

        # Open circuit
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

        # Wait and transition to HALF_OPEN
        time.sleep(0.15)
        breaker.can_execute()
        assert breaker.state == CircuitState.HALF_OPEN

        # Record successes
        breaker.record_success()
        assert breaker.state == CircuitState.HALF_OPEN

        breaker.record_success()
        assert breaker.state == CircuitState.CLOSED

    def test_half_open_reopens_on_failure(self) -> None:
        """Single failure in HALF_OPEN should reopen circuit."""
        breaker = CircuitBreaker(failure_threshold=2, reset_seconds=0.1)

        # Open circuit
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

        # Transition to HALF_OPEN
        time.sleep(0.15)
        breaker.can_execute()
        assert breaker.state == CircuitState.HALF_OPEN

        # Single failure should reopen
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

    def test_half_open_limits_concurrent_calls(self) -> None:
        """HALF_OPEN should limit concurrent calls."""
        breaker = CircuitBreaker(
            failure_threshold=2, reset_seconds=0.1, half_open_max_calls=1
        )

        # Open circuit
        breaker.record_failure()
        breaker.record_failure()

        # Transition to HALF_OPEN
        time.sleep(0.15)
        assert breaker.can_execute() is True
        assert breaker.state == CircuitState.HALF_OPEN

        # Second call should be rejected
        assert breaker.can_execute() is False

        # After recording success, should allow calls again
        breaker.record_success()
        assert breaker.can_execute() is True

    def test_manual_reset(self) -> None:
        """Manual reset should close circuit immediately."""
        breaker = CircuitBreaker(failure_threshold=2)

        # Open circuit
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

        # Manual reset
        breaker.reset()
        assert breaker.state == CircuitState.CLOSED
        assert breaker.can_execute() is True

    def test_get_stats(self) -> None:
        """Get stats should return current state information."""
        breaker = CircuitBreaker(failure_threshold=3)

        stats = breaker.get_stats()
        assert stats["state"] == CircuitState.CLOSED.value
        assert stats["failure_count"] == 0
        assert stats["success_count"] == 0

        # Record some failures
        breaker.record_failure()
        breaker.record_failure()

        stats = breaker.get_stats()
        assert stats["failure_count"] == 2
        assert stats["last_failure_time"] is not None

    def test_multiple_failures_required_to_open(self) -> None:
        """Circuit should require exact threshold to open."""
        breaker = CircuitBreaker(failure_threshold=5)

        # Record 4 failures (below threshold)
        for _ in range(4):
            breaker.record_failure()
            assert breaker.state == CircuitState.CLOSED

        # 5th failure should open circuit
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

    def test_concurrent_execution_tracking(self) -> None:
        """Circuit should track concurrent executions in HALF_OPEN."""
        breaker = CircuitBreaker(
            failure_threshold=1, reset_seconds=0.1, half_open_max_calls=2
        )

        # Open circuit
        breaker.record_failure()
        assert breaker.state == CircuitState.OPEN

        # Transition to HALF_OPEN
        time.sleep(0.15)

        # Should allow up to max_calls
        assert breaker.can_execute() is True
        assert breaker.can_execute() is True
        assert breaker.can_execute() is False

        # After recording results, should reset counter
        breaker.record_success()
        breaker.record_success()
        assert breaker.state == CircuitState.CLOSED

    @pytest.mark.parametrize(
        "failure_threshold,failures,should_open",
        [
            (3, 2, False),
            (3, 3, True),
            (5, 4, False),
            (5, 5, True),
            (1, 1, True),
        ],
    )
    def test_threshold_variations(
        self, failure_threshold: int, failures: int, should_open: bool
    ) -> None:
        """Test various threshold configurations."""
        breaker = CircuitBreaker(failure_threshold=failure_threshold)

        for _ in range(failures):
            breaker.record_failure()

        expected_state = CircuitState.OPEN if should_open else CircuitState.CLOSED
        assert breaker.state == expected_state
