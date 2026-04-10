from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch, call
from io import BytesIO

from openconn import ConnectorRegistry, ActionResult, ActionError

CREDENTIALS = {
    "token": "ya29.test",
    "refresh_token": "1//test",
    "client_id": "client.apps.googleusercontent.com",
    "client_secret": "secret",
    "token_uri": "https://oauth2.googleapis.com/token",
}


@pytest.fixture
def connector():
    return ConnectorRegistry.create("google_drive")


@pytest.fixture
def mock_service():
    with patch("openconn.connectors.google_drive.build") as mock_build:
        service = MagicMock()
        mock_build.return_value = service
        yield service


class TestConnect:
    async def test_stores_service(self, connector, mock_service):
        await connector.connect(CREDENTIALS)
        assert connector._service is not None

    async def test_connection_valid_creds(self, connector, mock_service):
        mock_service.files.return_value.list.return_value.execute.return_value = {"files": []}
        assert await connector.test_connection(CREDENTIALS) is True

    async def test_connection_invalid_creds(self, connector, mock_service):
        mock_service.files.return_value.list.return_value.execute.side_effect = Exception("invalid_credentials")
        assert await connector.test_connection(CREDENTIALS) is False


class TestListFiles:
    async def test_happy_path(self, connector, mock_service):
        mock_service.files.return_value.list.return_value.execute.return_value = {
            "files": [
                {"id": "1abc", "name": "Report.pdf", "webViewLink": "https://drive.google.com/file/1abc"},
                {"id": "2def", "name": "Notes.txt", "webViewLink": "https://drive.google.com/file/2def"},
            ]
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("list_files", {"query": "", "max_results": 10})
        assert isinstance(result, ActionResult)
        assert "files" in result.data
        assert len(result.data["files"]) == 2
        assert result.data["files"][0]["id"] == "1abc"
        assert result.data["files"][0]["name"] == "Report.pdf"
        assert result.data["files"][0]["url"] == "https://drive.google.com/file/1abc"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_service):
        mock_service.files.return_value.list.return_value.execute.side_effect = Exception("forbidden")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("list_files", {"query": ""})


class TestGetFile:
    async def test_happy_path(self, connector, mock_service):
        mock_service.files.return_value.get.return_value.execute.return_value = {
            "name": "Report.pdf",
            "mimeType": "application/pdf",
        }
        # MediaIoBaseDownload mock
        with patch("openconn.connectors.google_drive.MediaIoBaseDownload") as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl_cls.return_value = mock_dl
            # Simulate done=True on first call
            mock_dl.next_chunk.return_value = (MagicMock(progress=lambda: 1.0), True)

            # Mock get_media
            mock_service.files.return_value.get_media.return_value = MagicMock()

            await connector.connect(CREDENTIALS)
            result = await connector.execute_action("get_file", {"file_id": "1abc"})

        assert isinstance(result, ActionResult)
        assert result.data["name"] == "Report.pdf"
        assert result.data["mime_type"] == "application/pdf"
        assert "content" in result.data
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_service):
        mock_service.files.return_value.get.return_value.execute.side_effect = Exception("file_not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("get_file", {"file_id": "bad"})


class TestUploadFile:
    async def test_happy_path(self, connector, mock_service):
        mock_service.files.return_value.create.return_value.execute.return_value = {
            "id": "newfile123",
            "webViewLink": "https://drive.google.com/file/newfile123",
        }
        with patch("openconn.connectors.google_drive.MediaIoBaseUpload"):
            await connector.connect(CREDENTIALS)
            result = await connector.execute_action(
                "upload_file",
                {
                    "name": "upload.pdf",
                    "content": b"PDF content",
                    "mime_type": "application/pdf",
                    "folder_id": None,
                },
            )
        assert isinstance(result, ActionResult)
        assert result.data["file_id"] == "newfile123"
        assert result.data["url"] == "https://drive.google.com/file/newfile123"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_service):
        mock_service.files.return_value.create.return_value.execute.side_effect = Exception("quota_exceeded")
        with patch("openconn.connectors.google_drive.MediaIoBaseUpload"):
            await connector.connect(CREDENTIALS)
            with pytest.raises(ActionError):
                await connector.execute_action(
                    "upload_file",
                    {"name": "f.txt", "content": b"data", "mime_type": "text/plain"},
                )


class TestDeleteFile:
    async def test_happy_path(self, connector, mock_service):
        mock_service.files.return_value.delete.return_value.execute.return_value = None
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("delete_file", {"file_id": "1abc"})
        assert isinstance(result, ActionResult)
        assert result.data["file_id"] == "1abc"
        assert result.text

    async def test_raises_action_error_on_failure(self, connector, mock_service):
        mock_service.files.return_value.delete.return_value.execute.side_effect = Exception("not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("delete_file", {"file_id": "bad"})


class TestCreateFolder:
    async def test_happy_path(self, connector, mock_service):
        mock_service.files.return_value.create.return_value.execute.return_value = {
            "id": "folder123",
            "webViewLink": "https://drive.google.com/folder/folder123",
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("create_folder", {"name": "My Folder", "parent_id": None})
        assert isinstance(result, ActionResult)
        assert result.data["folder_id"] == "folder123"
        assert result.data["url"] == "https://drive.google.com/folder/folder123"
        assert result.text

    async def test_with_parent_id(self, connector, mock_service):
        mock_service.files.return_value.create.return_value.execute.return_value = {
            "id": "subfolder456",
            "webViewLink": "https://drive.google.com/folder/subfolder456",
        }
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("create_folder", {"name": "Sub Folder", "parent_id": "parent123"})
        assert result.data["folder_id"] == "subfolder456"

    async def test_raises_action_error_on_failure(self, connector, mock_service):
        mock_service.files.return_value.create.return_value.execute.side_effect = Exception("forbidden")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("create_folder", {"name": "Folder"})


class TestRegistry:
    def test_registered(self):
        assert "google_drive" in ConnectorRegistry.list()

    def test_has_expected_actions(self):
        cls = ConnectorRegistry.get("google_drive")
        action_keys = {a.key for a in cls.actions}
        assert action_keys >= {"list_files", "get_file", "upload_file", "delete_file", "create_folder"}
