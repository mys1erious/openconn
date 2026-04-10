# openconn — Build Spec

Single source of truth for building this project. Read this fully before writing any code.

## What This Is

A pip-installable, Python-native library of pre-built action connectors for external services (Slack, GitHub, Gmail, Notion, etc.).

**Design pillars:**
- **BYOC (Bring Your Own Credentials)** — caller always passes credentials, no auth storage, no cloud dependency
- **Action-oriented** — discrete actions ("send message", "create issue"), not ETL/data sync
- **Framework-agnostic** — plain Python async, no coupling to LangChain / pydantic-ai / CrewAI
- **Zero magic** — no hidden state, no global singletons, instantiate and call

**Install pattern:**
```bash
pip install openconn[slack]
pip install openconn[slack,github,notion]
pip install openconn[all]
```

---

## Repository Layout

```
openconn/          # repo root
├── pyproject.toml
├── README.md
├── CONTRIBUTING.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── openconn/      # main package
│   ├── __init__.py           # public API surface
│   ├── base.py               # all core schemas and BaseConnector
│   ├── exceptions.py         # all custom exceptions
│   ├── registry.py           # ConnectorRegistry + register_connector decorator
│   └── connectors/
│       ├── __init__.py       # empty
│       ├── slack.py
│       ├── github.py
│       ├── gmail.py
│       ├── google_sheets.py
│       ├── google_drive.py
│       ├── notion.py
│       ├── jira.py
│       ├── linear.py
│       ├── airtable.py
│       └── discord.py
└── tests/
    ├── conftest.py
    ├── test_base.py
    ├── test_registry.py
    └── connectors/
        ├── test_slack.py
        ├── test_github.py
        ├── test_gmail.py
        ├── test_google_sheets.py
        ├── test_google_drive.py
        ├── test_notion.py
        ├── test_jira.py
        ├── test_linear.py
        ├── test_airtable.py
        └── test_discord.py
```

---

## Core Schemas — `openconn/base.py`

Define these exactly. This is the public contract — do not change field names once published.

```python
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class ActionParam:
    name: str
    type: str                        # "string" | "integer" | "boolean" | "object" | "array"
    required: bool = True
    description: str = ""
    placeholder: str = ""
    default_value: Any = None


@dataclass
class ActionDefinition:
    key: str                         # snake_case, e.g. "send_message"
    label: str                       # human-readable, e.g. "Send Message"
    description: str
    params: list[ActionParam] = field(default_factory=list)
    output_schema: dict[str, str] = field(default_factory=dict)  # key -> type description
    # Optional flags
    destructive: bool = False        # marks write/delete actions
    files_mode: str | None = None    # "upload" if action accepts file bytes


@dataclass
class FileOutput:
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


@dataclass
class ActionResult:
    text: str = ""                   # human-readable summary of what happened
    data: dict[str, Any] = field(default_factory=dict)   # structured output
    files: list[FileOutput] = field(default_factory=list)


class BaseConnector(ABC):
    """All connectors extend this."""

    connector_key: ClassVar[str]     # unique slug, e.g. "slack"
    name: ClassVar[str]              # display name, e.g. "Slack"
    description: ClassVar[str]
    version: ClassVar[str]           # semver, e.g. "1.0.0"
    actions: ClassVar[list[ActionDefinition]] = []
    # Documents what credential fields the caller must provide
    # e.g. {"bot_token": "Slack bot token (xoxb-...)"}
    credential_schema: ClassVar[dict[str, str]] = {}

    @abstractmethod
    async def connect(self, credentials: dict[str, Any]) -> None:
        """Establish live connection and store on self. Called before execute_action."""

    @abstractmethod
    async def test_connection(self, credentials: dict[str, Any]) -> bool:
        """Return True if credentials are valid. Must not raise."""

    async def execute_action(self, action_key: str, params: dict[str, Any]) -> ActionResult:
        """Dispatch to action_{key}(**params). Do not override."""
        method = getattr(self, f"action_{action_key}", None)
        if method is None:
            raise ValueError(
                f"Connector '{self.connector_key}' has no action '{action_key}'. "
                f"Available: {[a.key for a in self.actions]}"
            )
        return await method(**params)
```

---

## Exceptions — `openconn/exceptions.py`

```python
class ConnectorError(Exception):
    """Base for all connector errors."""

class ConnectorNotFoundError(ConnectorError):
    """Raised when looking up an unregistered connector key."""

class ActionError(ConnectorError):
    """Raised when an action fails (auth error, API error, bad params)."""

class ConnectionError(ConnectorError):
    """Raised when connect() fails."""
```

---

## Registry — `openconn/registry.py`

```python
from __future__ import annotations
from typing import Type
from .base import BaseConnector
from .exceptions import ConnectorNotFoundError

_REGISTRY: dict[str, Type[BaseConnector]] = {}


def register_connector(cls: Type[BaseConnector]) -> Type[BaseConnector]:
    """Class decorator. Registers connector by its connector_key."""
    _REGISTRY[cls.connector_key] = cls
    return cls


class ConnectorRegistry:
    @staticmethod
    def get(key: str) -> Type[BaseConnector]:
        if key not in _REGISTRY:
            raise ConnectorNotFoundError(f"No connector registered for key '{key}'. Available: {list(_REGISTRY)}")
        return _REGISTRY[key]

    @staticmethod
    def create(key: str) -> BaseConnector:
        return ConnectorRegistry.get(key)()

    @staticmethod
    def list() -> list[str]:
        return list(_REGISTRY)

    @staticmethod
    def all_definitions() -> dict[str, dict]:
        """Return schema for every registered connector. Useful for UI/agent introspection."""
        result = {}
        for key, cls in _REGISTRY.items():
            result[key] = {
                "name": cls.name,
                "description": cls.description,
                "version": cls.version,
                "credential_schema": cls.credential_schema,
                "actions": [
                    {
                        "key": a.key,
                        "label": a.label,
                        "description": a.description,
                        "params": [
                            {
                                "name": p.name,
                                "type": p.type,
                                "required": p.required,
                                "description": p.description,
                                **({"default_value": p.default_value} if p.default_value is not None else {}),
                            }
                            for p in a.params
                        ],
                        "output_schema": a.output_schema,
                        **({"destructive": True} if a.destructive else {}),
                        **({"files_mode": a.files_mode} if a.files_mode else {}),
                    }
                    for a in cls.actions
                ],
            }
        return result
```

---

## Public API — `openconn/__init__.py`

```python
from .base import ActionDefinition, ActionParam, ActionResult, BaseConnector, FileOutput
from .exceptions import ActionError, ConnectorError, ConnectorNotFoundError, ConnectionError
from .registry import ConnectorRegistry, register_connector

# Import connectors so they self-register on package import.
# Each import is guarded: if the optional dep is missing, skip silently.

def _try_import(module: str) -> None:
    try:
        __import__(module)
    except ImportError:
        pass

_try_import("openconn.connectors.slack")
_try_import("openconn.connectors.github")
_try_import("openconn.connectors.gmail")
_try_import("openconn.connectors.google_sheets")
_try_import("openconn.connectors.google_drive")
_try_import("openconn.connectors.notion")
_try_import("openconn.connectors.jira")
_try_import("openconn.connectors.linear")
_try_import("openconn.connectors.airtable")
_try_import("openconn.connectors.discord")

__all__ = [
    "ActionDefinition",
    "ActionParam",
    "ActionResult",
    "BaseConnector",
    "FileOutput",
    "ActionError",
    "ConnectorError",
    "ConnectorNotFoundError",
    "ConnectionError",
    "ConnectorRegistry",
    "register_connector",
]
```

---

## Connector Implementation Contract

Every connector file must follow this exact pattern. No exceptions.

```python
# openconn/connectors/example.py
from __future__ import annotations
from typing import Any
from ..base import ActionDefinition, ActionParam, ActionResult, BaseConnector
from ..registry import register_connector


@register_connector
class ExampleConnector(BaseConnector):
    connector_key = "example"
    name = "Example"
    description = "One-line description of what this service is."
    version = "1.0.0"
    credential_schema = {
        "api_key": "API key from Example dashboard → Settings → API",
    }
    actions = [
        ActionDefinition(
            key="do_thing",
            label="Do Thing",
            description="Does a thing on Example.",
            params=[
                ActionParam(name="param_one", type="string", required=True, description="..."),
                ActionParam(name="param_two", type="string", required=False, description="...", default_value=""),
            ],
            output_schema={
                "id": "ID of the created resource",
                "url": "URL to view it",
            },
        ),
    ]

    # Live client stored after connect()
    _client: Any = None

    async def connect(self, credentials: dict[str, Any]) -> None:
        import example_sdk  # optional dep, imported here not at module top
        self._client = example_sdk.Client(api_key=credentials["api_key"])

    async def test_connection(self, credentials: dict[str, Any]) -> bool:
        try:
            await self.connect(credentials)
            # call cheapest possible API endpoint to verify
            return True
        except Exception:
            return False

    async def action_do_thing(self, param_one: str, param_two: str = "") -> ActionResult:
        response = self._client.do_thing(param_one=param_one, param_two=param_two)
        return ActionResult(
            text=f"Did the thing: {response.name}",
            data={"id": response.id, "url": response.url},
        )
```

**Rules:**
- All SDK imports go inside `connect()` or inside the `action_*` method — never at module top level. This allows the connector file to be imported even when the optional dep is not installed.
- `connect()` must store a live client on `self` for `action_*` methods to use.
- `action_*` methods receive only the params defined in `ActionDefinition`. No `**kwargs` dumps.
- Never raise from `action_*` — catch SDK errors and raise `ActionError("reason")` instead.
- Return `ActionResult.text` as a human sentence summarising what happened (for LLM consumption).
- Return `ActionResult.data` with all structured fields documented in `output_schema`.

---

## Connector Catalogue — Actions Per Connector

Build these in order. Each row = one connector file.

### Slack (`slack-sdk>=3.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `send_message` | Send Message | `channel`, `text` | `ts`, `channel` |
| `send_dm` | Send Direct Message | `user_email`, `text` | `ts`, `channel` |
| `get_channel_history` | Get Channel History | `channel`, `limit` | `messages` (list) |
| `create_channel` | Create Channel | `name` | `channel_id`, `name` |
| `list_channels` | List Channels | — | `channels` (list) |
| `upload_file` | Upload File | `channel`, `filename`, `content` (bytes) | `file_id`, `url` |

Credentials: `{"bot_token": "xoxb-..."}`

### GitHub (`PyGithub>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `create_issue` | Create Issue | `owner`, `repo`, `title`, `body` | `number`, `url` |
| `comment_on_issue` | Comment on Issue | `owner`, `repo`, `issue_number`, `body` | `comment_id`, `url` |
| `create_pr` | Create Pull Request | `owner`, `repo`, `title`, `body`, `head`, `base` | `number`, `url` |
| `get_issue` | Get Issue | `owner`, `repo`, `issue_number` | `title`, `body`, `state`, `url` |
| `list_issues` | List Issues | `owner`, `repo`, `state` | `issues` (list) |
| `close_issue` | Close Issue | `owner`, `repo`, `issue_number` | `number`, `state` | destructive |

Credentials: `{"token": "ghp_..."}`

### Gmail (`google-api-python-client>=2.0`, `google-auth>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `send_email` | Send Email | `to`, `subject`, `body`, `cc` (opt) | `message_id` |
| `get_email` | Get Email | `message_id` | `subject`, `from`, `body`, `date` |
| `list_emails` | List Emails | `query`, `max_results` | `emails` (list of id+subject) |
| `create_draft` | Create Draft | `to`, `subject`, `body` | `draft_id` |

Credentials: `{"token": "...", "refresh_token": "...", "client_id": "...", "client_secret": "...", "token_uri": "https://oauth2.googleapis.com/token"}`

### Google Sheets (`google-api-python-client>=2.0`, `google-auth>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `read_range` | Read Range | `spreadsheet_id`, `range` | `values` (2d list) |
| `write_range` | Write Range | `spreadsheet_id`, `range`, `values` | `updated_cells` |
| `append_rows` | Append Rows | `spreadsheet_id`, `range`, `values` | `updated_range` |
| `create_spreadsheet` | Create Spreadsheet | `title` | `spreadsheet_id`, `url` |
| `clear_range` | Clear Range | `spreadsheet_id`, `range` | `cleared_range` | destructive |

Credentials: same OAuth shape as Gmail.

### Google Drive (`google-api-python-client>=2.0`, `google-auth>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `list_files` | List Files | `query`, `max_results` | `files` (list of id+name+url) |
| `get_file` | Get File | `file_id` | `name`, `content` (bytes), `mime_type` |
| `upload_file` | Upload File | `name`, `content` (bytes), `mime_type`, `folder_id` (opt) | `file_id`, `url` |
| `delete_file` | Delete File | `file_id` | `file_id` | destructive |
| `create_folder` | Create Folder | `name`, `parent_id` (opt) | `folder_id`, `url` |

Credentials: same OAuth shape as Gmail.

### Notion (`notion-client>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `create_page` | Create Page | `parent_id`, `title`, `content` (markdown) | `page_id`, `url` |
| `get_page` | Get Page | `page_id` | `title`, `content`, `url` |
| `update_page` | Update Page | `page_id`, `title` (opt), `content` (opt) | `page_id` |
| `search` | Search | `query`, `max_results` | `results` (list of id+title+url) |
| `query_database` | Query Database | `database_id`, `filter` (opt) | `rows` (list) |
| `create_database_row` | Create Database Row | `database_id`, `properties` | `page_id`, `url` |

Credentials: `{"token": "secret_..."}`

### Jira (`atlassian-python-api>=3.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `create_issue` | Create Issue | `project_key`, `summary`, `description`, `issue_type` | `key`, `url` |
| `get_issue` | Get Issue | `issue_key` | `summary`, `description`, `status`, `assignee`, `url` |
| `update_issue` | Update Issue | `issue_key`, `summary` (opt), `description` (opt) | `key` |
| `transition_issue` | Transition Issue | `issue_key`, `transition_name` | `key`, `status` |
| `add_comment` | Add Comment | `issue_key`, `body` | `comment_id` |
| `list_issues` | List Issues (JQL) | `jql`, `max_results` | `issues` (list) |

Credentials: `{"url": "https://yourcompany.atlassian.net", "username": "email", "api_token": "..."}`

### Linear (`gql>=3.0` or `httpx>=0.25`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `create_issue` | Create Issue | `team_id`, `title`, `description` (opt), `priority` (opt) | `id`, `identifier`, `url` |
| `get_issue` | Get Issue | `issue_id` | `title`, `description`, `state`, `url` |
| `update_issue` | Update Issue | `issue_id`, `title` (opt), `description` (opt), `state_id` (opt) | `id` |
| `list_issues` | List Issues | `team_id`, `max_results` | `issues` (list) |
| `list_teams` | List Teams | — | `teams` (list of id+name) |

Credentials: `{"api_key": "lin_api_..."}`

### Airtable (`pyairtable>=2.0`)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `list_records` | List Records | `base_id`, `table_name`, `max_records` (opt) | `records` (list) |
| `get_record` | Get Record | `base_id`, `table_name`, `record_id` | `fields` (dict) |
| `create_record` | Create Record | `base_id`, `table_name`, `fields` (dict) | `record_id` |
| `update_record` | Update Record | `base_id`, `table_name`, `record_id`, `fields` | `record_id` |
| `delete_record` | Delete Record | `base_id`, `table_name`, `record_id` | `record_id` | destructive |

Credentials: `{"api_key": "pat..."}`

### Discord (`discord.py>=2.0` or direct `httpx` calls — prefer httpx for bots)
| Action key | Label | Key params | Output fields |
|---|---|---|---|
| `send_message` | Send Message | `channel_id`, `content` | `message_id` |
| `send_dm` | Send DM | `user_id`, `content` | `message_id` |
| `get_guild_channels` | List Channels | `guild_id` | `channels` (list) |
| `create_thread` | Create Thread | `channel_id`, `name`, `message_id` | `thread_id` |

Credentials: `{"bot_token": "Bot ..."}`

---

## pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "openconn"
version = "0.1.0"
description = "Pre-built action connectors for external services — bring your own credentials"
readme = "README.md"
license = { text = "MIT" }
requires-python = ">=3.11"
dependencies = []   # core has zero deps

[project.optional-dependencies]
slack         = ["slack-sdk>=3.0"]
github        = ["PyGithub>=2.0"]
gmail         = ["google-api-python-client>=2.0", "google-auth>=2.0", "google-auth-oauthlib>=1.0"]
google-sheets = ["google-api-python-client>=2.0", "google-auth>=2.0", "google-auth-oauthlib>=1.0"]
google-drive  = ["google-api-python-client>=2.0", "google-auth>=2.0", "google-auth-oauthlib>=1.0"]
notion        = ["notion-client>=2.0"]
jira          = ["atlassian-python-api>=3.0"]
linear        = ["httpx>=0.25"]
airtable      = ["pyairtable>=2.0"]
discord       = ["httpx>=0.25"]
all = [
    "slack-sdk>=3.0",
    "PyGithub>=2.0",
    "google-api-python-client>=2.0",
    "google-auth>=2.0",
    "google-auth-oauthlib>=1.0",
    "notion-client>=2.0",
    "atlassian-python-api>=3.0",
    "httpx>=0.25",
    "pyairtable>=2.0",
]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-mock>=3.12",
    "ruff>=0.4",
    "mypy>=1.10",
]

[project.urls]
Homepage = "https://github.com/YOUR_USERNAME/openconn"
Repository = "https://github.com/YOUR_USERNAME/openconn"

[tool.pytest.ini_options]
asyncio_mode = "auto"

[tool.ruff]
line-length = 100
target-version = "py311"
```

---

## Test Pattern

Every connector test follows this structure exactly.

```python
# tests/connectors/test_slack.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from openconn import ConnectorRegistry, ActionResult

CREDENTIALS = {"bot_token": "xoxb-test-token"}


@pytest.fixture
def connector():
    return ConnectorRegistry.create("slack")


@pytest.fixture
def mock_client():
    """Patch the underlying SDK client."""
    with patch("openconn.connectors.slack.WebClient") as mock_cls:
        client = MagicMock()
        mock_cls.return_value = client
        yield client


class TestConnect:
    async def test_connect_stores_client(self, connector, mock_client):
        await connector.connect(CREDENTIALS)
        assert connector._client is not None

    async def test_test_connection_returns_true_on_valid_creds(self, connector, mock_client):
        mock_client.auth_test.return_value = {"ok": True}
        result = await connector.test_connection(CREDENTIALS)
        assert result is True

    async def test_test_connection_returns_false_on_invalid_creds(self, connector, mock_client):
        mock_client.auth_test.side_effect = Exception("invalid_auth")
        result = await connector.test_connection(CREDENTIALS)
        assert result is False


class TestSendMessage:
    async def test_send_message_returns_action_result(self, connector, mock_client):
        mock_client.chat_postMessage.return_value = {"ts": "123.456", "channel": "C123"}
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("send_message", {"channel": "#general", "text": "hello"})
        assert isinstance(result, ActionResult)
        assert result.data["ts"] == "123.456"
        assert "general" in result.text or result.text  # non-empty human summary

    async def test_send_message_raises_action_error_on_api_failure(self, connector, mock_client):
        from openconn import ActionError
        mock_client.chat_postMessage.side_effect = Exception("channel_not_found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("send_message", {"channel": "#nonexistent", "text": "hi"})


class TestRegistry:
    def test_slack_registered(self):
        assert "slack" in ConnectorRegistry.list()

    def test_slack_has_actions(self):
        cls = ConnectorRegistry.get("slack")
        assert len(cls.actions) > 0
        keys = [a.key for a in cls.actions]
        assert "send_message" in keys
```

**Rules for tests:**
- Mock at the SDK client level, not at the connector method level
- Always test: `connect()`, `test_connection()` happy + sad path, each action happy path, each action error path
- `asyncio_mode = "auto"` is set — all test methods are `async def`, no `@pytest.mark.asyncio` needed
- Never make real API calls in tests

---

## How to Add a New Connector — Checklist

Follow this order exactly:

1. Add the optional dep to `pyproject.toml` under `[project.optional-dependencies]` and to `all`
2. Create `openconn/connectors/{key}.py` following the implementation contract
3. Add `_try_import("openconn.connectors.{key}")` to `__init__.py`
4. Create `tests/connectors/test_{key}.py` following the test pattern
5. Run `uv run pytest tests/connectors/test_{key}.py -v` — all tests must pass
6. Run `uv run ruff check openconn/connectors/{key}.py`
7. Add connector to the table in README.md

---

## CI — `.github/workflows/ci.yml`

```yaml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - run: uv sync --extra all --extra dev
      - run: uv run ruff check openconn/
      - run: uv run pytest tests/ -v --tb=short
```

---

## Must-Follow Rules

- **Zero top-level SDK imports** — always import inside `connect()` or `action_*`. This allows the module to load even without the optional dep installed.
- **Never raise raw exceptions from `action_*`** — always catch and raise `ActionError("human reason")`
- **`ActionResult.text` must always be a human sentence** — it will be read by LLMs
- **`ActionResult.data` keys must exactly match `output_schema` keys** in the `ActionDefinition`
- **`connect()` must be called before any `action_*` can be used** — do not auto-connect inside actions
- **`test_connection()` must never raise** — return `False` on any failure
- **No global state** — no module-level clients, no singletons
- **`credential_schema` must document every field the caller needs to provide** — this is the connector's public API contract for auth
