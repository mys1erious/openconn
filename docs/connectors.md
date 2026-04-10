# Connector Reference

Per-connector credential schemas and action reference tables.

---

## Slack

**Extra:** `openconn[slack]`
**SDK:** `slack-sdk>=3.0`

### Credentials

```python
{
    "bot_token": "xoxb-..."   # Slack bot token — OAuth & Permissions page in your Slack App dashboard
}
```

### Actions

| Key | Label | Description | Params | Output keys |
|-----|-------|-------------|--------|-------------|
| `send_message` | Send Message | Post a message to a Slack channel | `channel` (string, required), `text` (string, required) | `ts`, `channel` |
| `send_dm` | Send Direct Message | Send a DM to a user by email address | `user_email` (string, required), `text` (string, required) | `ts`, `channel` |
| `get_channel_history` | Get Channel History | Retrieve recent messages from a channel | `channel` (string, required), `limit` (integer, optional, default: 50) | `messages` |
| `create_channel` | Create Channel | Create a new public channel | `name` (string, required) | `channel_id`, `name` |
| `list_channels` | List Channels | List all public channels in the workspace | — | `channels` |
| `upload_file` | Upload File | Upload a file to a channel | `channel` (string, required), `filename` (string, required), `content` (bytes, required) | `file_id`, `url` |

#### Output schema details

**`send_message` / `send_dm`**

| Key | Type | Description |
|-----|------|-------------|
| `ts` | string | Message timestamp (unique ID) |
| `channel` | string | Channel the message was posted to |

**`get_channel_history`**

| Key | Type | Description |
|-----|------|-------------|
| `messages` | list | Each item has `ts`, `text`, and `user` fields |

**`create_channel`**

| Key | Type | Description |
|-----|------|-------------|
| `channel_id` | string | ID of the created channel |
| `name` | string | Name of the created channel |

**`list_channels`**

| Key | Type | Description |
|-----|------|-------------|
| `channels` | list | Each item has `id` and `name` fields |

**`upload_file`**

| Key | Type | Description |
|-----|------|-------------|
| `file_id` | string | ID of the uploaded file |
| `url` | string | Permalink URL to the uploaded file |

---

## Google Drive

**Extra:** `openconn[google-drive]`
**SDK:** `google-api-python-client>=2.0`, `google-auth>=2.0`, `google-auth-oauthlib>=1.0`

### Credentials

```python
{
    "token":          "ya29.a...",   # OAuth2 access token
    "refresh_token":  "1//...",      # OAuth2 refresh token
    "client_id":      "....apps.googleusercontent.com",
    "client_secret":  "...",
    "token_uri":      "https://oauth2.googleapis.com/token",   # optional, this is the default
}
```

Obtain credentials via the Google Cloud Console — create an OAuth 2.0 Client ID under **APIs & Services → Credentials**, enable the Drive API, and run the OAuth flow to get tokens.

### Actions

| Key | Label | Description | Params | Output keys | Flags |
|-----|-------|-------------|--------|-------------|-------|
| `list_files` | List Files | List files, optionally filtered by a query | `query` (string, optional), `max_results` (integer, optional, default: 10) | `files` | — |
| `get_file` | Get File | Download a file by Drive file ID | `file_id` (string, required) | `name`, `content`, `mime_type` | — |
| `upload_file` | Upload File | Upload bytes to Drive | `name` (string, required), `content` (bytes, required), `mime_type` (string, required), `folder_id` (string, optional) | `file_id`, `url` | `files_mode="upload"` |
| `delete_file` | Delete File | Permanently delete a file | `file_id` (string, required) | `file_id` | `destructive=True` |
| `create_folder` | Create Folder | Create a new folder | `name` (string, required), `parent_id` (string, optional) | `folder_id`, `url` | — |

#### Output schema details

**`list_files`**

| Key | Type | Description |
|-----|------|-------------|
| `files` | list | Each item has `id`, `name`, and `url` (webViewLink) fields |

**`get_file`**

| Key | Type | Description |
|-----|------|-------------|
| `name` | string | File name |
| `content` | bytes | Raw file content |
| `mime_type` | string | MIME type of the file |

**`upload_file`**

| Key | Type | Description |
|-----|------|-------------|
| `file_id` | string | Drive file ID of the uploaded file |
| `url` | string | Google Drive web view URL |

**`delete_file`**

| Key | Type | Description |
|-----|------|-------------|
| `file_id` | string | ID of the deleted file |

**`create_folder`**

| Key | Type | Description |
|-----|------|-------------|
| `folder_id` | string | Drive folder ID |
| `url` | string | Google Drive web view URL |
