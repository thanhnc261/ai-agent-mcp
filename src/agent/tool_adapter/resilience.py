"""Resilience patterns for fault tolerance.

This module provides:
- Circuit breaker pattern to prevent cascading failures
- State management (CLOSED, OPEN, HALF_OPEN)
- Automatic recovery attempts
"""

from __future__ import annotations

import time
from enum import Enum
from threading import Lock


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation, requests allowed
    OPEN = "open"  # Failure threshold reached, requests blocked
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance.

    The circuit breaker prevents cascading failures by stopping requests
    to a failing service after a threshold is reached. It automatically
    attempts recovery after a reset timeout.

    States:
    - CLOSED: Normal operation, all requests allowed
    - OPEN: Service is failing, all requests blocked
    - HALF_OPEN: Testing recovery with limited requests

    Example:
        breaker = CircuitBreaker(failure_threshold=5, reset_seconds=30)

        if breaker.can_execute():
            try:
                result = call_service()
                breaker.record_success()
            except Exception:
                breaker.record_failure()
        else:
            # Circuit is open, service unavailable
            raise CircuitOpenError()
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        success_threshold: int = 2,
        reset_seconds: int = 30,
        half_open_max_calls: int = 1,
    ) -> None:
        """Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            success_threshold: Number of successes to close circuit from half-open
            reset_seconds: Time to wait before attempting recovery
            half_open_max_calls: Max concurrent calls in half-open state
        """
        self.failure_threshold = failure_threshold
        self.success_threshold = success_threshold
        self.reset_seconds = reset_seconds
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: float | None = None
        self._half_open_calls = 0
        self._lock = Lock()

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        with self._lock:
            return self._state

    def can_execute(self) -> bool:
        """Check if request execution is allowed.

        Returns:
            True if request can proceed, False if circuit is open
        """
        with self._lock:
            # Check if we should transition from OPEN to HALF_OPEN
            if self._state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self._transition_to_half_open()
                else:
                    return False

            # In HALF_OPEN state, limit concurrent calls
            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    return False
                self._half_open_calls += 1

            return True

    def record_success(self) -> None:
        """Record a successful request execution."""
        with self._lock:
            # Reset failure count on success
            self._failure_count = 0

            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                self._half_open_calls -= 1

                # Close circuit after success threshold reached
                if self._success_count >= self.success_threshold:
                    self._transition_to_closed()

    def record_failure(self) -> None:
        """Record a failed request execution."""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                self._half_open_calls -= 1
                # Single failure in HALF_OPEN reopens circuit
                self._transition_to_open()

            elif self._state == CircuitState.CLOSED:
                # Open circuit if failure threshold reached
                if self._failure_count >= self.failure_threshold:
                    self._transition_to_open()

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self._last_failure_time is None:
            return False
        return (time.time() - self._last_failure_time) >= self.reset_seconds

    def _transition_to_closed(self) -> None:
        """Transition to CLOSED state."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._half_open_calls = 0

    def _transition_to_open(self) -> None:
        """Transition to OPEN state."""
        self._state = CircuitState.OPEN
        self._success_count = 0
        self._half_open_calls = 0

    def _transition_to_half_open(self) -> None:
        """Transition to HALF_OPEN state."""
        self._state = CircuitState.HALF_OPEN
        self._success_count = 0
        self._half_open_calls = 0

    def reset(self) -> None:
        """Manually reset circuit breaker to CLOSED state."""
        with self._lock:
            self._transition_to_closed()
            self._last_failure_time = None

    def get_stats(self) -> dict[str, int | str | float | None]:
        """Get current circuit breaker statistics.

        Returns:
            Dictionary with state and counter information
        """
        with self._lock:
            return {
                "state": self._state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "half_open_calls": self._half_open_calls,
                "last_failure_time": self._last_failure_time,
            }
