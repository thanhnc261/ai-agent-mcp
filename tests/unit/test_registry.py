"""Unit tests for tool registry."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
import respx

from agent.config.settings import AgentSettings, RuntimeConfig, ServiceConfig
from agent.tool_adapter.registry import ToolRegistry
from agent.tool_adapter.schemas import (
    ToolSpec,
)


@pytest.fixture
def mock_settings() -> AgentSettings:
    """Create mock settings with test services."""
    return AgentSettings(
        anthropic_api_key="sk-ant-api-key-1234567890abcdef",
        services=[
            ServiceConfig(
                name="odoo",
                base_url="https://mock-odoo.test",
                token="sk-odoo-token-1234567890",
                enabled=True,
                manifest_path="/mcp/manifest.json",
            ),
            ServiceConfig(
                name="airtable",
                base_url="https://mock-airtable.test",
                token="sk-airtable-key-0987654321",
                enabled=True,
                manifest_path="/mcp/manifest.json",
            ),
            ServiceConfig(
                name="disabled_service",
                base_url="https://disabled.test",
                token="sk-disabled-token-abcd1234",
                enabled=False,
            ),
        ],
        runtime=RuntimeConfig(timeout_ms_default=5000),
    )


@pytest.fixture
def sample_manifest_data() -> dict[str, Any]:
    """Create sample manifest data."""
    return {
        "mcp": "fastmcp",
        "service": "odoo",
        "version": "1.0.0",
        "tools": [
            {
                "name": "get_purchase_orders",
                "description": "Fetch purchase orders within a time window",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "since_hours": {"type": "integer", "minimum": 1, "maximum": 168}
                    },
                    "required": ["since_hours"],
                },
                "output_schema": {
                    "type": "object",
                    "properties": {"orders": {"type": "array"}},
                },
                "endpoint": {"method": "GET", "path": "/api/purchase_orders"},
            }
        ],
    }


@pytest.fixture
def odoo_manifest_data() -> dict[str, Any]:
    """Odoo manifest with 2 tools."""
    return {
        "mcp": "fastmcp",
        "service": "odoo",
        "version": "1.0.0",
        "tools": [
            {
                "name": "get_purchase_orders",
                "description": "Fetch purchase orders within a time window",
                "input_schema": {"type": "object", "properties": {}},
                "output_schema": {"type": "object", "properties": {}},
                "endpoint": {"method": "GET", "path": "/api/pos"},
            },
            {
                "name": "get_sales_orders",
                "description": "Fetch sales orders within a time window",
                "input_schema": {"type": "object", "properties": {}},
                "output_schema": {"type": "object", "properties": {}},
                "endpoint": {"method": "GET", "path": "/api/sales"},
            },
        ],
    }


@pytest.fixture
def airtable_manifest_data() -> dict[str, Any]:
    """Airtable manifest with 1 tool."""
    return {
        "mcp": "fastmcp",
        "service": "airtable",
        "version": "2.0.0",
        "tools": [
            {
                "name": "get_records",
                "description": "Fetch records from Airtable base",
                "input_schema": {"type": "object", "properties": {}},
                "output_schema": {"type": "object", "properties": {}},
                "endpoint": {"method": "GET", "path": "/api/records"},
            }
        ],
    }


class TestToolRegistry:
    """Test ToolRegistry initialization and manifest loading."""

    @respx.mock
    async def test_initialize_loads_enabled_services(
        self,
        mock_settings: AgentSettings,
        odoo_manifest_data: dict[str, Any],
        airtable_manifest_data: dict[str, Any],
    ) -> None:
        """Test that initialize loads only enabled services."""
        # Mock manifest endpoints
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=airtable_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        # Should load 2 services (odoo and airtable), skip disabled_service
        assert len(registry._manifests) == 2
        assert "odoo" in registry._manifests
        assert "airtable" in registry._manifests
        assert "disabled_service" not in registry._manifests

        # Should have 3 tools total (2 from odoo, 1 from airtable)
        tool_names = registry.get_tool_names()
        assert len(tool_names) == 3
        assert "odoo.get_purchase_orders" in tool_names
        assert "odoo.get_sales_orders" in tool_names
        assert "airtable.get_records" in tool_names

        await registry.close()

    @respx.mock
    async def test_initialize_validates_manifests(
        self, mock_settings: AgentSettings
    ) -> None:
        """Test that invalid manifests are rejected."""
        # Mock invalid manifest (missing required field)
        invalid_manifest = {"mcp": "fastmcp"}  # Missing service, version, tools

        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=invalid_manifest)
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=invalid_manifest)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        # Both services should fail to load
        assert len(registry._manifests) == 0
        assert len(registry.get_tool_names()) == 0

        await registry.close()

    @respx.mock
    async def test_initialize_handles_http_errors(
        self,
        mock_settings: AgentSettings,
        odoo_manifest_data: dict[str, Any],
    ) -> None:
        """Test graceful handling of HTTP errors during manifest fetch."""
        # Odoo returns 500, Airtable succeeds
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(500, text="Internal Server Error")
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        # Only airtable should load
        assert len(registry._manifests) == 1
        assert "airtable" in registry._manifests
        assert "odoo" not in registry._manifests

        await registry.close()

    @respx.mock
    async def test_initialize_handles_network_errors(
        self,
        mock_settings: AgentSettings,
        odoo_manifest_data: dict[str, Any],
    ) -> None:
        """Test graceful handling of network errors."""
        # Odoo times out, Airtable succeeds
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            side_effect=httpx.ConnectTimeout("Connection timeout")
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        # Only airtable should load
        assert len(registry._manifests) == 1
        assert "airtable" in registry._manifests

        await registry.close()

    @respx.mock
    async def test_get_tool_specs_returns_all_specs(
        self,
        mock_settings: AgentSettings,
        odoo_manifest_data: dict[str, Any],
        airtable_manifest_data: dict[str, Any],
    ) -> None:
        """Test get_tool_specs returns all tool specifications."""
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=airtable_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        specs = registry.get_tool_specs()

        assert len(specs) == 3
        assert "odoo.get_purchase_orders" in specs
        assert "odoo.get_sales_orders" in specs
        assert "airtable.get_records" in specs

        # Check that specs are ToolSpec instances
        assert isinstance(specs["odoo.get_purchase_orders"], ToolSpec)
        assert specs["odoo.get_purchase_orders"].name == "get_purchase_orders"

        await registry.close()

    @respx.mock
    async def test_call_tool_raises_for_unknown_tool(
        self, mock_settings: AgentSettings, odoo_manifest_data: dict[str, Any]
    ) -> None:
        """Test calling an unknown tool raises ValueError."""
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        with pytest.raises(ValueError, match=r"Tool 'unknown\.tool' not found"):
            await registry.call_tool("unknown.tool", {})

        await registry.close()

    @respx.mock
    async def test_reload_refreshes_manifests(
        self,
        mock_settings: AgentSettings,
        odoo_manifest_data: dict[str, Any],
    ) -> None:
        """Test reload() refreshes manifest data."""
        # Initial manifest with 2 tools
        initial_manifest = odoo_manifest_data.copy()

        # Updated manifest with 1 tool
        updated_manifest = odoo_manifest_data.copy()
        updated_manifest["tools"] = [odoo_manifest_data["tools"][0]]

        route = respx.get("https://mock-odoo.test/mcp/manifest.json")
        route.mock(return_value=httpx.Response(200, json=initial_manifest))

        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        assert len(registry.get_tool_names()) == 4  # 2 odoo + 2 airtable

        # Change the mock response
        route.mock(return_value=httpx.Response(200, json=updated_manifest))

        # Reload
        await registry.reload()

        assert len(registry.get_tool_names()) == 3  # 1 odoo + 2 airtable

        await registry.close()

    @respx.mock
    async def test_close_cleans_up_resources(
        self, mock_settings: AgentSettings, odoo_manifest_data: dict[str, Any]
    ) -> None:
        """Test close() cleans up all resources."""
        respx.get("https://mock-odoo.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )
        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        assert len(registry._callers) == 2
        assert len(registry._manifests) == 2
        assert len(registry._tools) > 0

        await registry.close()

        assert len(registry._callers) == 0
        assert len(registry._manifests) == 0
        assert len(registry._tools) == 0

    @respx.mock
    async def test_manifest_with_authorization_header(
        self, mock_settings: AgentSettings, odoo_manifest_data: dict[str, Any]
    ) -> None:
        """Test that manifest requests include authorization header."""
        route = respx.get("https://mock-odoo.test/mcp/manifest.json")
        route.mock(return_value=httpx.Response(200, json=odoo_manifest_data))

        respx.get("https://mock-airtable.test/mcp/manifest.json").mock(
            return_value=httpx.Response(200, json=odoo_manifest_data)
        )

        registry = ToolRegistry(mock_settings)
        await registry.initialize()

        # Check that authorization header was sent
        assert route.called
        request = route.calls.last.request
        assert "Authorization" in request.headers
        assert request.headers["Authorization"] == "Bearer sk-odoo-token-1234567890"

        await registry.close()
