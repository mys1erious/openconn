from __future__ import annotations

from typing import Any

from ..base import ActionDefinition, ActionParam, ActionResult, BaseConnector
from ..registry import register_connector

try:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload
except ImportError:  # optional dep — only needed at runtime
    build = None  # type: ignore[assignment]
    MediaIoBaseDownload = None  # type: ignore[assignment,misc]
    MediaIoBaseUpload = None  # type: ignore[assignment,misc]


@register_connector
class GoogleDriveConnector(BaseConnector):
    connector_key = "google_drive"
    name = "Google Drive"
    description = "List, upload, download, and manage files and folders in Google Drive."
    version = "1.0.0"
    credential_schema = {
        "token": "OAuth2 access token",
        "refresh_token": "OAuth2 refresh token",
        "client_id": "OAuth2 client ID from Google Cloud Console",
        "client_secret": "OAuth2 client secret from Google Cloud Console",
        "token_uri": "Token endpoint URI (default: https://oauth2.googleapis.com/token)",
    }
    actions = [
        ActionDefinition(
            key="list_files",
            label="List Files",
            description="List files in Google Drive, optionally filtered by a query.",
            params=[
                ActionParam(
                    name="query",
                    type="string",
                    required=False,
                    description="Drive query string (e.g. \"name contains 'report'\").",
                    default_value="",
                ),
                ActionParam(
                    name="max_results",
                    type="integer",
                    required=False,
                    description="Maximum number of files to return.",
                    default_value=10,
                ),
            ],
            output_schema={"files": "List of files with id, name, and url fields"},
        ),
        ActionDefinition(
            key="get_file",
            label="Get File",
            description="Download a file from Google Drive by its ID.",
            params=[
                ActionParam(name="file_id", type="string", description="Google Drive file ID."),
            ],
            output_schema={
                "name": "File name",
                "content": "File content as bytes",
                "mime_type": "MIME type of the file",
            },
        ),
        ActionDefinition(
            key="upload_file",
            label="Upload File",
            description="Upload a file to Google Drive.",
            params=[
                ActionParam(name="name", type="string", description="Name for the uploaded file."),
                ActionParam(
                    name="content",
                    type="string",
                    description="File content as bytes.",
                    placeholder="bytes",
                ),
                ActionParam(name="mime_type", type="string", description="MIME type of the file."),
                ActionParam(
                    name="folder_id",
                    type="string",
                    required=False,
                    description="Parent folder ID. Leave empty for root.",
                    default_value=None,
                ),
            ],
            output_schema={"file_id": "ID of the uploaded file", "url": "Google Drive view URL"},
            files_mode="upload",
        ),
        ActionDefinition(
            key="delete_file",
            label="Delete File",
            description="Permanently delete a file from Google Drive.",
            params=[
                ActionParam(
                    name="file_id", type="string", description="Google Drive file ID to delete."
                ),
            ],
            output_schema={"file_id": "ID of the deleted file"},
            destructive=True,
        ),
        ActionDefinition(
            key="create_folder",
            label="Create Folder",
            description="Create a new folder in Google Drive.",
            params=[
                ActionParam(name="name", type="string", description="Name of the new folder."),
                ActionParam(
                    name="parent_id",
                    type="string",
                    required=False,
                    description="Parent folder ID. Leave empty for root.",
                    default_value=None,
                ),
            ],
            output_schema={
                "folder_id": "ID of the created folder",
                "url": "Google Drive URL to the folder",
            },
        ),
    ]

    _service: Any = None

    async def connect(self, credentials: dict[str, Any]) -> None:
        import os

        os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
        from google.oauth2.credentials import Credentials

        creds = Credentials(
            token=credentials.get("token"),
            refresh_token=credentials.get("refresh_token"),
            token_uri=credentials.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=credentials.get("client_id"),
            client_secret=credentials.get("client_secret"),
        )
        self._service = build("drive", "v3", credentials=creds)

    async def test_connection(self, credentials: dict[str, Any]) -> bool:
        try:
            await self.connect(credentials)
            self._service.files().list(pageSize=1).execute()
            return True
        except Exception:
            return False

    async def action_list_files(self, query: str = "", max_results: int = 10) -> ActionResult:
        from ..exceptions import ActionError

        try:
            response = (
                self._service.files()
                .list(q=query, pageSize=max_results, fields="files(id,name,webViewLink)")
                .execute()
            )
        except Exception as e:
            raise ActionError(str(e)) from e
        files = [
            {"id": f["id"], "name": f["name"], "url": f.get("webViewLink", "")}
            for f in response.get("files", [])
        ]
        return ActionResult(
            text=f"Found {len(files)} files in Google Drive.",
            data={"files": files},
        )

    async def action_get_file(self, file_id: str) -> ActionResult:
        from io import BytesIO

        from ..exceptions import ActionError

        try:
            metadata = self._service.files().get(fileId=file_id, fields="name,mimeType").execute()
            request = self._service.files().get_media(fileId=file_id)
            buffer = BytesIO()
            downloader = MediaIoBaseDownload(buffer, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            content = buffer.getvalue()
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"Downloaded file '{metadata['name']}' from Google Drive.",
            data={
                "name": metadata["name"],
                "content": content,
                "mime_type": metadata["mimeType"],
            },
        )

    async def action_upload_file(
        self,
        name: str,
        content: bytes,
        mime_type: str,
        folder_id: str | None = None,
    ) -> ActionResult:
        from io import BytesIO

        from ..exceptions import ActionError

        try:
            metadata: dict[str, Any] = {"name": name, "mimeType": mime_type}
            if folder_id:
                metadata["parents"] = [folder_id]
            media = MediaIoBaseUpload(BytesIO(content), mimetype=mime_type)
            response = (
                self._service.files()
                .create(body=metadata, media_body=media, fields="id,webViewLink")
                .execute()
            )
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"File '{name}' uploaded to Google Drive.",
            data={"file_id": response["id"], "url": response.get("webViewLink", "")},
        )

    async def action_delete_file(self, file_id: str) -> ActionResult:
        from ..exceptions import ActionError

        try:
            self._service.files().delete(fileId=file_id).execute()
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"File {file_id} deleted from Google Drive.",
            data={"file_id": file_id},
        )

    async def action_create_folder(self, name: str, parent_id: str | None = None) -> ActionResult:
        from ..exceptions import ActionError

        try:
            metadata: dict[str, Any] = {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
            }
            if parent_id:
                metadata["parents"] = [parent_id]
            response = (
                self._service.files().create(body=metadata, fields="id,webViewLink").execute()
            )
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"Folder '{name}' created in Google Drive.",
            data={"folder_id": response["id"], "url": response.get("webViewLink", "")},
        )
