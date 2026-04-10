"""
Using openconn connectors as tools inside a pydantic-ai agent.

The pattern: wrap execute_action calls as @agent.tool functions.
The agent reads ActionDefinition schemas to know what params to pass.

Install:
    uv add openconn[slack] pydantic-ai

Run:
    uv run python examples/with_pydantic_ai.py
"""

import asyncio
from pydantic_ai import Agent
from openconn import ConnectorRegistry

SLACK_CREDENTIALS = {"bot_token": "xoxb-your-token-here"}


async def main() -> None:
    slack = ConnectorRegistry.create("slack")
    await slack.connect(SLACK_CREDENTIALS)

    agent = Agent(
        "openai:gpt-4o",
        system_prompt="You are a helpful assistant that can send Slack messages.",
        deps_type=None,
    )

    @agent.tool_plain
    async def send_slack_message(channel: str, text: str) -> str:
        """Send a message to a Slack channel."""
        result = await slack.execute_action(
            "send_message",
            {"channel": channel, "text": text},
        )
        return result.text

    @agent.tool_plain
    async def list_slack_channels() -> list[dict]:
        """List all available Slack channels."""
        result = await slack.execute_action("list_channels", {})
        return result.data["channels"]

    response = await agent.run(
        "Send a message to #general saying the deployment was successful."
    )
    print(response.data)


if __name__ == "__main__":
    asyncio.run(main())
