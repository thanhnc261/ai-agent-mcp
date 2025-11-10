"""Dynamic tool registry for MCP services.

This module loads MCP manifests from configured services and builds
Claude SDK tools dynamically. Supports parallel loading, validation,
and graceful degradation.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog

from agent.config.settings import AgentSettings, ServiceConfig
from agent.tool_adapter.caller import ToolCaller
from agent.tool_adapter.errors import ManifestError
from agent.tool_adapter.schemas import MCPManifest, ToolSpec

logger = structlog.get_logger(__name__)


class ToolRegistry:
    """Dynamic registry for MCP tools.

    Loads manifests from configured services, validates them,
    and builds callable tools that can be used by the agent.
    """

    def __init__(self, settings: AgentSettings) -> None:
        """Initialize registry with settings.

        Args:
            settings: Agent configuration with service definitions
        """
        self.settings = settings
        self._manifests: dict[str, MCPManifest] = {}
        self._callers: dict[str, ToolCaller] = {}
        self._tools: dict[str, tuple[ToolSpec, ToolCaller]] = {}

    async def initialize(self) -> None:
        """Load all manifests and build tools.

        Fetches manifests from all enabled services in parallel.
        Services that fail to load are logged but don't prevent
        other services from being registered.
        """
        enabled_services = [svc for svc in self.settings.services if svc.enabled]

        logger.info("initializing_registry", service_count=len(enabled_services))

        # Fetch all manifests in parallel
        tasks = [self._fetch_manifest(svc) for svc in enabled_services]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        for svc, result in zip(enabled_services, results, strict=True):
            if isinstance(result, Exception):
                logger.error(
                    "manifest_fetch_failed",
                    service=svc.name,
                    error=str(result),
                )
                continue

            # Type narrowing: result is MCPManifest here
            assert not isinstance(result, BaseException)  # For mypy
            manifest: MCPManifest = result
            self._manifests[svc.name] = manifest
            self._callers[svc.name] = ToolCaller(
                service_name=svc.name,
                base_url=str(svc.base_url),
                token=svc.token,
                timeout_default=self.settings.runtime.timeout_ms_default,
            )

            logger.info(
                "manifest_loaded",
                service=svc.name,
                tool_count=len(manifest.tools),
                version=manifest.version,
            )

        # Build tool registry
        self._build_tools()

        logger.info(
            "registry_initialized",
            total_tools=len(self._tools),
            services=list(self._manifests.keys()),
        )

    async def _fetch_manifest(self, service: ServiceConfig) -> MCPManifest:
        """Fetch and validate manifest from service.

        Args:
            service: Service configuration

        Returns:
            Validated MCPManifest

        Raises:
            ManifestError: If manifest fetch or validation fails
        """
        base = str(service.base_url).rstrip("/")
        path = service.manifest_path.lstrip("/")
        url = f"{base}/{path}"

        logger.debug("fetching_manifest", service=service.name, url=url)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    headers={"Authorization": f"Bearer {service.token}"},
                    timeout=10.0,
                )
                response.raise_for_status()

                manifest_data = response.json()

                # Validate and parse
                manifest = MCPManifest(**manifest_data)

                logger.debug(
                    "manifest_validated",
                    service=service.name,
                    tool_count=len(manifest.tools),
                )

                return manifest

        except httpx.HTTPStatusError as e:
            msg = f"HTTP {e.response.status_code} fetching manifest from {url}"
            raise ManifestError(msg) from e
        except httpx.RequestError as e:
            msg = f"Network error fetching manifest from {url}: {e}"
            raise ManifestError(msg) from e
        except Exception as e:
            msg = f"Failed to parse manifest from {url}: {e}"
            raise ManifestError(msg) from e

    def _build_tools(self) -> None:
        """Build internal tool registry from manifests.

        Creates a mapping of tool_name -> (ToolSpec, ToolCaller)
        for all tools across all services.
        """
        self._tools = {}

        for service_name, manifest in self._manifests.items():
            caller = self._callers[service_name]

            for tool_spec in manifest.tools:
                tool_name = f"{service_name}.{tool_spec.name}"
                self._tools[tool_name] = (tool_spec, caller)

                logger.debug("tool_registered", tool_name=tool_name)

    async def call_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        """Call a registered tool by name.

        Args:
            tool_name: Full tool name (service.tool_name)
            arguments: Tool arguments (will be validated)

        Returns:
            Tool result as dictionary

        Raises:
            ValueError: If tool not found
        """
        if tool_name not in self._tools:
            available = ", ".join(self._tools.keys())
            msg = f"Tool '{tool_name}' not found. Available: {available}"
            raise ValueError(msg)

        tool_spec, caller = self._tools[tool_name]

        logger.info("calling_tool", tool_name=tool_name, arguments=arguments)

        result = await caller.call_tool(tool_spec, arguments)

        # Return as dict
        return result.model_dump()

    def get_tool_names(self) -> list[str]:
        """Get list of all registered tool names.

        Returns:
            List of tool names in format "service.tool_name"
        """
        return list(self._tools.keys())

    def get_tool_specs(self) -> dict[str, ToolSpec]:
        """Get all tool specifications.

        Returns:
            Mapping of tool_name -> ToolSpec
        """
        return {name: spec for name, (spec, _) in self._tools.items()}

    async def reload(self) -> None:
        """Reload manifests and rebuild tools.

        Useful for hot-reloading configuration changes.
        """
        logger.info("reloading_registry")

        # Close existing callers
        await self.close()

        # Re-initialize
        await self.initialize()

    async def close(self) -> None:
        """Cleanup resources.

        Closes all HTTP clients for tool callers.
        """
        logger.info("closing_registry")

        for caller in self._callers.values():
            await caller.close()

        self._callers.clear()
        self._manifests.clear()
        self._tools.clear()
