from __future__ import annotations

from typing import Any

from ..base import ActionDefinition, ActionParam, ActionResult, BaseConnector
from ..registry import register_connector

try:
    from slack_sdk import WebClient
except ImportError:  # optional dep — only needed at runtime
    WebClient = None  # type: ignore[assignment,misc]


@register_connector
class SlackConnector(BaseConnector):
    connector_key = "slack"
    name = "Slack"
    description = "Send messages, DMs, manage channels, and upload files via the Slack API."
    version = "1.0.0"
    credential_schema = {
        "bot_token": "Slack bot token — found in your Slack App dashboard under OAuth & Permissions (starts with xoxb-)"
    }
    actions = [
        ActionDefinition(
            key="send_message",
            label="Send Message",
            description="Post a message to a Slack channel.",
            params=[
                ActionParam(
                    name="channel",
                    type="string",
                    description="Channel ID or name (e.g. C12345 or #general).",
                ),
                ActionParam(name="text", type="string", description="Message text to send."),
            ],
            output_schema={
                "ts": "Message timestamp (unique ID)",
                "channel": "Channel the message was posted to",
            },
        ),
        ActionDefinition(
            key="send_dm",
            label="Send Direct Message",
            description="Send a direct message to a user identified by email address.",
            params=[
                ActionParam(
                    name="user_email", type="string", description="Email address of the recipient."
                ),
                ActionParam(name="text", type="string", description="Message text to send."),
            ],
            output_schema={"ts": "Message timestamp (unique ID)", "channel": "DM channel ID"},
        ),
        ActionDefinition(
            key="get_channel_history",
            label="Get Channel History",
            description="Retrieve recent messages from a Slack channel.",
            params=[
                ActionParam(name="channel", type="string", description="Channel ID (e.g. C12345)."),
                ActionParam(
                    name="limit",
                    type="integer",
                    required=False,
                    description="Max number of messages to return.",
                    default_value=50,
                ),
            ],
            output_schema={"messages": "List of messages with ts, text, and user fields"},
        ),
        ActionDefinition(
            key="create_channel",
            label="Create Channel",
            description="Create a new public Slack channel.",
            params=[
                ActionParam(
                    name="name", type="string", description="Channel name (lowercase, no spaces)."
                ),
            ],
            output_schema={
                "channel_id": "ID of the created channel",
                "name": "Name of the created channel",
            },
        ),
        ActionDefinition(
            key="list_channels",
            label="List Channels",
            description="List all public channels in the workspace.",
            params=[],
            output_schema={"channels": "List of channels with id and name fields"},
        ),
        ActionDefinition(
            key="upload_file",
            label="Upload File",
            description="Upload a file to a Slack channel.",
            params=[
                ActionParam(
                    name="channel", type="string", description="Channel ID to upload the file to."
                ),
                ActionParam(name="filename", type="string", description="Name of the file."),
                ActionParam(
                    name="content",
                    type="string",
                    description="File content as bytes.",
                    placeholder="bytes",
                ),
            ],
            output_schema={
                "file_id": "ID of the uploaded file",
                "url": "Permalink URL to the uploaded file",
            },
            files_mode="upload",
        ),
    ]

    _client: Any = None

    async def connect(self, credentials: dict[str, Any]) -> None:
        self._client = WebClient(token=credentials["bot_token"])

    async def test_connection(self, credentials: dict[str, Any]) -> bool:
        try:
            await self.connect(credentials)
            self._client.auth_test()
            return True
        except Exception:
            return False

    async def action_send_message(self, channel: str, text: str) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = self._client.chat_postMessage(channel=channel, text=text)
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"Message sent to channel {response['channel']}.",
            data={"ts": response["ts"], "channel": response["channel"]},
        )

    async def action_send_dm(self, user_email: str, text: str) -> ActionResult:
        from ..exceptions import ActionError

        try:
            user_resp = self._client.users_lookupByEmail(email=user_email)
            user_id = user_resp["user"]["id"]
            conv_resp = self._client.conversations_open(users=user_id)
            channel_id = conv_resp["channel"]["id"]
            msg_resp = self._client.chat_postMessage(channel=channel_id, text=text)
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"Direct message sent to {user_email}.",
            data={"ts": msg_resp["ts"], "channel": msg_resp["channel"]},
        )

    async def action_get_channel_history(self, channel: str, limit: int = 50) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = self._client.conversations_history(channel=channel, limit=limit)
        except Exception as e:
            raise ActionError(str(e)) from e
        messages = [
            {"ts": m.get("ts", ""), "text": m.get("text", ""), "user": m.get("user", "")}
            for m in response.get("messages", [])
        ]
        return ActionResult(
            text=f"Retrieved {len(messages)} messages from channel {channel}.",
            data={"messages": messages},
        )

    async def action_create_channel(self, name: str) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = self._client.conversations_create(name=name)
        except Exception as e:
            raise ActionError(str(e)) from e
        channel = response["channel"]
        return ActionResult(
            text=f"Channel #{channel['name']} created successfully.",
            data={"channel_id": channel["id"], "name": channel["name"]},
        )

    async def action_list_channels(self) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = self._client.conversations_list()
        except Exception as e:
            raise ActionError(str(e)) from e
        channels = [{"id": c["id"], "name": c["name"]} for c in response.get("channels", [])]
        return ActionResult(
            text=f"Found {len(channels)} channels in the workspace.",
            data={"channels": channels},
        )

    async def action_upload_file(self, channel: str, filename: str, content: bytes) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = self._client.files_upload_v2(
                channel=channel,
                filename=filename,
                content=content,
            )
        except Exception as e:
            raise ActionError(str(e)) from e
        file_info = response["file"]
        return ActionResult(
            text=f"File '{filename}' uploaded to channel {channel}.",
            data={"file_id": file_info["id"], "url": file_info["permalink"]},
        )
