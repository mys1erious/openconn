"""
Basic Google Drive usage — list, upload, and download files.

Install:
    uv add openconn[google-drive]

Credentials — OAuth2 (from your OAuth flow):
    token, refresh_token, client_id, client_secret, token_uri

Run:
    uv run python examples/basic_google_drive.py
"""

import asyncio
from openconn import ConnectorRegistry

CREDENTIALS = {
    "token": "ya29.your-access-token",
    "refresh_token": "1//your-refresh-token",
    "client_id": "your-client-id.apps.googleusercontent.com",
    "client_secret": "your-client-secret",
    "token_uri": "https://oauth2.googleapis.com/token",
}


async def main() -> None:
    connector = ConnectorRegistry.create("google_drive")
    await connector.connect(CREDENTIALS)

    # List recent files
    result = await connector.execute_action(
        "list_files",
        {"query": "", "max_results": 5},
    )
    print(result.text)
    for f in result.data["files"]:
        print(f"  {f['name']} — {f['url']}")

    # Upload a file
    content = b"Hello from openconn!"
    result = await connector.execute_action(
        "upload_file",
        {
            "name": "openconn-test.txt",
            "content": content,
            "mime_type": "text/plain",
        },
    )
    print(result.text)
    file_id = result.data["file_id"]
    print(f"  Uploaded: {result.data['url']}")

    # Download it back
    result = await connector.execute_action("get_file", {"file_id": file_id})
    print(f"  Content: {result.data['content'].decode()}")

    # Clean up
    await connector.execute_action("delete_file", {"file_id": file_id})
    print("  Deleted.")


if __name__ == "__main__":
    asyncio.run(main())
