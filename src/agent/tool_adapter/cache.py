"""Simple in-memory TTL cache for tool responses.

Provides optional caching for GET requests to reduce load on upstream services.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class CacheEntry:
    """Cache entry with value and expiration."""

    value: Any
    expires_at: float


class ResponseCache:
    """Simple in-memory TTL cache.

    Thread-safe for async operations. Stores responses with configurable TTL.
    """

    def __init__(self, ttl_seconds: int = 60, max_size: int = 1000) -> None:
        """Initialize cache.

        Args:
            ttl_seconds: Time-to-live in seconds
            max_size: Maximum number of entries
        """
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size
        self._cache: dict[str, CacheEntry] = {}

    def _make_key(self, tool_name: str, arguments: dict[str, Any]) -> str:
        """Generate cache key from tool name and arguments.

        Args:
            tool_name: Name of the tool
            arguments: Tool arguments

        Returns:
            Hex digest cache key
        """
        # Sort arguments for consistent key generation
        sorted_args = str(sorted(arguments.items()))
        key_str = f"{tool_name}:{sorted_args}"
        return hashlib.sha256(key_str.encode()).hexdigest()

    def get(self, tool_name: str, arguments: dict[str, Any]) -> Any | None:
        """Get cached value if exists and not expired.

        Args:
            tool_name: Name of the tool
            arguments: Tool arguments

        Returns:
            Cached value or None if not found/expired
        """
        key = self._make_key(tool_name, arguments)

        if key not in self._cache:
            return None

        entry = self._cache[key]

        # Check if expired
        if time.time() > entry.expires_at:
            del self._cache[key]
            return None

        return entry.value

    def set(self, tool_name: str, arguments: dict[str, Any], value: Any) -> None:
        """Store value in cache with TTL.

        Args:
            tool_name: Name of the tool
            arguments: Tool arguments
            value: Value to cache
        """
        # Evict oldest entries if at max size
        if len(self._cache) >= self.max_size:
            # Remove oldest entry (simple FIFO eviction)
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]

        key = self._make_key(tool_name, arguments)
        expires_at = time.time() + self.ttl_seconds

        self._cache[key] = CacheEntry(value=value, expires_at=expires_at)

    def clear(self) -> None:
        """Clear all cached entries."""
        self._cache.clear()

    def size(self) -> int:
        """Get current cache size.

        Returns:
            Number of entries in cache
        """
        return len(self._cache)

    def cleanup_expired(self) -> int:
        """Remove expired entries.

        Returns:
            Number of entries removed
        """
        now = time.time()
        expired_keys = [
            key for key, entry in self._cache.items() if now > entry.expires_at
        ]

        for key in expired_keys:
            del self._cache[key]

        return len(expired_keys)
