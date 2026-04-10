from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from openconn import ConnectorRegistry, ActionResult, ActionError

CREDENTIALS = {"bot_token": "xoxb-test"}


@pytest.fixture
def connector():
    return ConnectorRegistry.create("slack")


@pytest.fixture
def mock_client():
    with patch("openconn.connectors.slack.WebClient") as mock_cls:
        client = MagicMock()
        mock_cls.return_value = client
        yield client


class TestConnect:
    async def test_stores_client(self, connector, mock_client):
        await connector.connect(CREDENTIALS)
        assert connector._client is not None

    async def test_connection_valid_creds(self, connector, mock_client):
        mock_client.auth_test.return_value = {"ok": True}
        assert await connector.test_connection(CREDENTIALS) is True

    async def test_connection_invalid_creds(self, connector, mock_client):
        mock_client.auth_test.side_effect = Exception("invalid_auth")
        assert await connector.test_connection(CREDENTIALS) is False


class TestSendMessage:
    async def test_happy_path(self, connector, mock_client):
        mock_client.chat_postMessage.return_value = {
            "ok": True,
            "ts": "1234567890.123456",
            "channel": "C12345",
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("send_message", {"channel": "C12345", "text": "Hello"})
        assert isinstance(result, ActionResult)
        assert result.data["ts"] == "1234567890.123456"
        assert result.data["channel"] == "C12345"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.chat_postMessage.side_effect = Exception("channel_not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("send_message", {"channel": "bad", "text": "Hi"})


class TestSendDm:
    async def test_happy_path(self, connector, mock_client):
        mock_client.users_lookupByEmail.return_value = {"ok": True, "user": {"id": "U12345"}}
        mock_client.conversations_open.return_value = {"ok": True, "channel": {"id": "D12345"}}
        mock_client.chat_postMessage.return_value = {
            "ok": True,
            "ts": "1234567890.123456",
            "channel": "D12345",
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("send_dm", {"user_email": "user@example.com", "text": "Hello DM"})
        assert isinstance(result, ActionResult)
        assert result.data["ts"] == "1234567890.123456"
        assert result.data["channel"] == "D12345"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.users_lookupByEmail.side_effect = Exception("users_not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("send_dm", {"user_email": "bad@example.com", "text": "Hi"})


class TestGetChannelHistory:
    async def test_happy_path(self, connector, mock_client):
        mock_client.conversations_history.return_value = {
            "ok": True,
            "messages": [
                {"ts": "123.456", "text": "Hello", "user": "U1"},
                {"ts": "123.457", "text": "World", "user": "U2"},
            ],
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("get_channel_history", {"channel": "C12345", "limit": 50})
        assert isinstance(result, ActionResult)
        assert "messages" in result.data
        assert len(result.data["messages"]) == 2
        assert result.data["messages"][0]["ts"] == "123.456"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.conversations_history.side_effect = Exception("channel_not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("get_channel_history", {"channel": "bad"})


class TestCreateChannel:
    async def test_happy_path(self, connector, mock_client):
        mock_client.conversations_create.return_value = {
            "ok": True,
            "channel": {"id": "C99999", "name": "my-channel"},
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("create_channel", {"name": "my-channel"})
        assert isinstance(result, ActionResult)
        assert result.data["channel_id"] == "C99999"
        assert result.data["name"] == "my-channel"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.conversations_create.side_effect = Exception("name_taken")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("create_channel", {"name": "taken"})


class TestListChannels:
    async def test_happy_path(self, connector, mock_client):
        mock_client.conversations_list.return_value = {
            "ok": True,
            "channels": [
                {"id": "C1", "name": "general"},
                {"id": "C2", "name": "random"},
            ],
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("list_channels", {})
        assert isinstance(result, ActionResult)
        assert "channels" in result.data
        assert len(result.data["channels"]) == 2
        assert result.data["channels"][0]["id"] == "C1"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.conversations_list.side_effect = Exception("missing_scope")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("list_channels", {})


class TestUploadFile:
    async def test_happy_path(self, connector, mock_client):
        mock_client.files_upload_v2.return_value = {
            "ok": True,
            "file": {"id": "F12345", "permalink": "https://slack.com/files/F12345"},
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action(
            "upload_file",
            {"channel": "C12345", "filename": "test.txt", "content": b"hello"},
        )
        assert isinstance(result, ActionResult)
        assert result.data["file_id"] == "F12345"
        assert result.data["url"] == "https://slack.com/files/F12345"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.files_upload_v2.side_effect = Exception("invalid_channel")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action(
                "upload_file",
                {"channel": "bad", "filename": "f.txt", "content": b"data"},
            )


class TestRegistry:
    def test_registered(self):
        assert "slack" in ConnectorRegistry.list()

    def test_has_expected_actions(self):
        cls = ConnectorRegistry.get("slack")
        action_keys = {a.key for a in cls.actions}
        assert action_keys >= {"send_message", "send_dm", "get_channel_history", "create_channel", "list_channels", "upload_file"}
