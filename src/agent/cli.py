"""CLI entrypoint for agent operations.

Provides command-line interface for testing and running the agent locally.
"""

from __future__ import annotations

import asyncio

import structlog
import typer

from agent.app import build_agent
from agent.config.settings import load_settings

app = typer.Typer(add_completion=False)
logger = structlog.get_logger(__name__)


@app.command()
def query(
    message: str = typer.Argument(..., help="User message/query for the agent"),
    max_turns: int = typer.Option(10, help="Maximum conversation turns"),
) -> None:
    """Execute a query using the agent with MCP tools."""

    async def _run() -> None:
        """Async runner for the query command."""
        agent = await build_agent()

        logger.info("running_agent", user_message=message)

        try:
            result = await agent.run(message, max_turns=max_turns)

            typer.echo("\n" + "=" * 80)
            typer.echo("AGENT RESPONSE:")
            typer.echo("=" * 80)
            typer.echo(result)
            typer.echo("=" * 80 + "\n")

        except Exception as e:
            logger.exception("agent_run_failed", error_type=type(e).__name__)
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(code=1) from e

    asyncio.run(_run())


@app.command()
def check_health() -> None:
    """Check health of all configured MCP services."""

    async def _run() -> None:
        """Async runner for health check."""
        settings = load_settings()

        typer.echo(f"\nConfigured services: {len(settings.services)}\n")

        for svc in settings.services:
            status = "✓ enabled " if svc.enabled else "✗ disabled"
            typer.echo(f"  {status} - {svc.name}: {svc.base_url}")

        typer.echo(f"\nLog level: {settings.log_level}")
        typer.echo(f"Log format: {settings.log_format}\n")

    asyncio.run(_run())


@app.command()
def list_tools() -> None:
    """List all available MCP tools from configured services."""

    async def _run() -> None:
        """Async runner for listing tools."""
        agent = await build_agent()

        tool_specs = agent.registry.get_tool_specs()

        typer.echo(f"\nAvailable tools: {len(tool_specs)}\n")

        for tool_name, spec in tool_specs.items():
            typer.echo(f"  • {tool_name}")
            typer.echo(f"    {spec.description}")
            typer.echo()

    asyncio.run(_run())


if __name__ == "__main__":
    app()
