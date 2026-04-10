"""
Basic Slack usage — send a message and a DM.

Install:
    uv add openconn[slack]

Run:
    uv run python examples/basic_slack.py
"""

import asyncio
from openconn import ConnectorRegistry

CREDENTIALS = {
    "bot_token": "xoxb-your-token-here",
}


async def main() -> None:
    connector = ConnectorRegistry.create("slack")
    await connector.connect(CREDENTIALS)

    # Send a channel message
    result = await connector.execute_action(
        "send_message",
        {"channel": "#general", "text": "Hello from openconn!"},
    )
    print(result.text)           # "Message sent to #general."
    print(result.data["ts"])     # Slack message timestamp

    # Send a DM by email
    result = await connector.execute_action(
        "send_dm",
        {"user_email": "someone@example.com", "text": "Hey, this is automated."},
    )
    print(result.text)

    # List channels
    result = await connector.execute_action("list_channels", {})
    for ch in result.data["channels"]:
        print(f"  #{ch['name']} ({ch['id']})")


if __name__ == "__main__":
    asyncio.run(main())
