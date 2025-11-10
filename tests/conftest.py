"""Shared pytest fixtures for all tests."""

from __future__ import annotations

from typing import Any

import pytest

from agent.config.settings import AgentSettings, ServiceConfig


@pytest.fixture
def mock_settings() -> AgentSettings:
    """Mock settings for testing."""
    return AgentSettings(
        anthropic_api_key="test_key_1234567890",
        services=[
            ServiceConfig(
                name="odoo",
                base_url="https://mock-odoo.test",
                token="test_token_12345",
                enabled=True,
            )
        ],
    )


@pytest.fixture
def sample_manifest_data() -> dict[str, Any]:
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


@pytest.fixture
def sample_tool_spec_data() -> dict[str, Any]:
    """Sample tool spec data for tests."""
    return {
        "name": "test_tool",
        "description": "Test tool for resilience testing and validation",
        "input_schema": {"type": "object", "properties": {}},
        "output_schema": {"type": "object", "properties": {}},
        "endpoint": {"method": "GET", "path": "/test"},
        "timeout_ms": 1000,
    }
