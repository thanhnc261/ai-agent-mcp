"""Agent bootstrap using Anthropic SDK.

This module initializes the agent with all MCP tools and provides
a high-level interface for running agent tasks.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog
from anthropic import Anthropic
from anthropic.types import MessageParam, ToolParam, ToolUseBlock

from agent.config.settings import AgentSettings, load_settings
from agent.tool_adapter.observability import configure_logging
from agent.tool_adapter.registry import ToolRegistry

logger = structlog.get_logger(__name__)


class Agent:
    """AI agent that can call MCP tools.

    Manages the conversation loop with Claude, handling tool calls
    and responses automatically.
    """

    def __init__(
        self,
        client: Anthropic,
        model: str,
        system_prompt: str,
        registry: ToolRegistry,
    ) -> None:
        """Initialize agent.

        Args:
            client: Anthropic API client
            model: Model name (e.g., "claude-sonnet-4-20250514")
            system_prompt: System prompt for the agent
            registry: Tool registry with loaded MCP tools
        """
        self.client = client
        self.model = model
        self.system_prompt = system_prompt
        self.registry = registry
        self.conversation_history: list[MessageParam] = []

    async def run(self, user_message: str, max_turns: int = 10) -> str:
        """Run agent with a user message.

        Args:
            user_message: User's input message
            max_turns: Maximum conversation turns (to prevent infinite loops)

        Returns:
            Agent's final response text
        """
        logger.info("agent_run_started", user_message=user_message[:100])

        # Add user message to conversation
        self.conversation_history.append({"role": "user", "content": user_message})

        # Build tools for Claude API
        tools = self._build_tools()

        turn = 0
        while turn < max_turns:
            turn += 1

            logger.debug("agent_turn", turn=turn)

            # Call Claude API
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=self.system_prompt,
                messages=self.conversation_history,
                tools=tools or None,  # type: ignore[arg-type]
            )

            # Add assistant response to history
            self.conversation_history.append(
                {"role": "assistant", "content": response.content}
            )

            # Check if we're done (no tool use)
            tool_uses = [
                block for block in response.content if block.type == "tool_use"
            ]

            if not tool_uses:
                # Extract text response
                text_blocks = [
                    block.text for block in response.content if block.type == "text"
                ]
                final_response = "\n".join(text_blocks)

                logger.info(
                    "agent_run_completed",
                    turns=turn,
                    response_length=len(final_response),
                )

                return final_response

            # Execute tool calls
            tool_results = await self._execute_tools(tool_uses)

            # Add tool results to history
            self.conversation_history.append(
                {"role": "user", "content": tool_results}  # type: ignore[typeddict-item]
            )

        logger.warning("agent_max_turns_reached", max_turns=max_turns)
        return "Maximum conversation turns reached. Please try again with a simpler request."

    async def _execute_tools(
        self, tool_uses: list[ToolUseBlock]
    ) -> list[dict[str, Any]]:
        """Execute tool calls and return results.

        Args:
            tool_uses: List of tool use blocks from Claude

        Returns:
            List of tool result dicts for Claude API
        """
        results = []

        for tool_use in tool_uses:
            tool_name = tool_use.name
            arguments = tool_use.input

            logger.info(
                "executing_tool",
                tool_name=tool_name,
                tool_use_id=tool_use.id,
            )

            try:
                result = await self.registry.call_tool(tool_name, arguments)

                # Check if this is an error result
                if "code" in result and result.get("code") != "OK":
                    logger.warning(
                        "tool_returned_error",
                        tool_name=tool_name,
                        error_code=result.get("code"),
                    )

                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": str(result),
                    }
                )

            except Exception:
                logger.exception(
                    "tool_execution_failed",
                    tool_name=tool_name,
                )

                # Type ignore: is_error field is bool but TypedDict expects str
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": "Tool execution failed",
                        "is_error": True,  # type: ignore[dict-item]
                    }
                )

        return results

    def _build_tools(self) -> list[ToolParam]:
        """Build tool definitions for Claude API.

        Returns:
            List of tool parameter dicts for Anthropic SDK
        """
        tools: list[ToolParam] = []
        tool_specs = self.registry.get_tool_specs()

        for tool_name, spec in tool_specs.items():
            tools.append(
                {
                    "name": tool_name,
                    "description": spec.description,
                    "input_schema": spec.input_schema,
                }
            )

        return tools

    def reset_conversation(self) -> None:
        """Reset conversation history."""
        self.conversation_history = []
        logger.info("conversation_reset")


async def build_agent(settings: AgentSettings | None = None) -> Agent:
    """Build and configure agent with MCP tools.

    Args:
        settings: Agent settings (loads from config if None)

    Returns:
        Configured Agent instance
    """
    if settings is None:
        settings = load_settings()

    # Configure logging
    configure_logging(
        log_level=settings.log_level,
        log_format=settings.log_format,
    )

    logger.info("building_agent", services=len(settings.services))

    # Initialize tool registry
    registry = ToolRegistry(settings)
    await registry.initialize()

    tool_count = len(registry.get_tool_names())
    logger.info("tools_loaded", tool_count=tool_count)

    # Load system prompt
    prompt_path = Path(__file__).parent / "config" / "prompts" / "system_prompt.txt"
    system_prompt = prompt_path.read_text()

    # Create Anthropic client
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Create agent
    agent = Agent(
        client=client,
        model="claude-sonnet-4-20250514",
        system_prompt=system_prompt,
        registry=registry,
    )

    logger.info("agent_built")

    return agent
