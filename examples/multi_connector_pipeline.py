"""
Multi-connector pipeline — no agent framework needed.

Scenario: read a file from Google Drive, summarise it, post the summary to Slack.
Shows that openconn is plain async Python — compose connectors however you want.

Install:
    uv add openconn[google-drive,slack]

Run:
    uv run python examples/multi_connector_pipeline.py
"""

import asyncio
from openconn import ConnectorRegistry

DRIVE_CREDENTIALS = {
    "token": "ya29.your-access-token",
    "refresh_token": "1//your-refresh-token",
    "client_id": "your-client-id.apps.googleusercontent.com",
    "client_secret": "your-client-secret",
    "token_uri": "https://oauth2.googleapis.com/token",
}
SLACK_CREDENTIALS = {"bot_token": "xoxb-your-token-here"}


async def main() -> None:
    drive = ConnectorRegistry.create("google_drive")
    slack = ConnectorRegistry.create("slack")

    await asyncio.gather(
        drive.connect(DRIVE_CREDENTIALS),
        slack.connect(SLACK_CREDENTIALS),
    )

    # 1. Pull a file from Drive
    file_result = await drive.execute_action(
        "get_file",
        {"file_id": "your-file-id-here"},
    )
    content = file_result.data["content"].decode()
    name = file_result.data["name"]

    # 2. (your summarisation logic here — LLM call, regex, whatever)
    summary = f"Summary of '{name}': {content[:200]}..."

    # 3. Post to Slack
    await slack.execute_action(
        "send_message",
        {"channel": "#reports", "text": summary},
    )
    print(f"Posted summary of '{name}' to #reports.")


if __name__ == "__main__":
    asyncio.run(main())
