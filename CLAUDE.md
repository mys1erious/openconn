# CLAUDE.md — openconn

Agent configuration and single source of truth for this repository.
Read this fully before writing any code.

## What This Is

`openconn` — a pip-installable, Python-native library of pre-built action connectors for external services (Slack, Google Drive, GitHub, Notion, etc.).

**Three design pillars:**
- **BYOC** — caller always passes credentials. No auth storage, no cloud dependency.
- **Action-oriented** — discrete actions (`send_message`, `upload_file`), not ETL/data sync.
- **Framework-agnostic** — plain Python async. No coupling to LangChain, pydantic-ai, or any agent framework.

**Install pattern:**
```bash
uv add openconn[slack]
uv add openconn[slack,github,google-drive]
uv add openconn[all]
```

---

## Dev Commands

```bash
uv sync --extra all --extra dev   # install everything
uv run pytest tests/ -v           # run all tests
uv run pytest tests/connectors/test_slack.py -v   # single connector
uv run ruff check openconn/       # lint
uv run ruff format openconn/      # format
```

All commands use `uv run`. Never use bare `python` or `pip`.

---

## Repository Layout

```
openconn/                        # repo root
├── CLAUDE.md                    # this file — agent config
├── openconn-SPEC.md             # full build spec (schemas, catalogue, patterns)
├── pyproject.toml
├── README.md
├── CONTRIBUTING.md
├── .github/
│   └── workflows/
│       └── ci.yml
├── docs/
│   ├── connectors.md            # per-connector credential schemas + action reference
│   └── adding-a-connector.md   # step-by-step guide for contributors
├── openconn/                    # main package
│   ├── __init__.py              # public API + guarded connector imports
│   ├── base.py                  # ActionParam, ActionDefinition, FileOutput, ActionResult, BaseConnector
│   ├── exceptions.py            # ConnectorError, ConnectorNotFoundError, ActionError, ConnectionError
│   ├── registry.py              # ConnectorRegistry + @register_connector decorator
│   └── connectors/
│       ├── __init__.py          # empty
│       ├── slack.py
│       └── google_drive.py
└── tests/
    ├── conftest.py              # shared fixtures (none needed yet)
    ├── test_base.py             # tests for schemas and BaseConnector contract
    ├── test_registry.py         # tests for ConnectorRegistry
    └── connectors/
        ├── test_slack.py
        └── test_google_drive.py
```

---

## Core Schemas — `openconn/base.py`

These are the **public contract**. Never change field names after publishing.

```python
@dataclass
class ActionParam:
    name: str
    type: str           # "string" | "integer" | "boolean" | "object" | "array"
    required: bool = True
    description: str = ""
    placeholder: str = ""
    default_value: Any = None

@dataclass
class ActionDefinition:
    key: str            # snake_case
    label: str          # human-readable
    description: str
    params: list[ActionParam] = field(default_factory=list)
    output_schema: dict[str, str] = field(default_factory=dict)  # key -> description
    destructive: bool = False
    files_mode: str | None = None   # "upload" if action accepts file bytes

@dataclass
class FileOutput:
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"

@dataclass
class ActionResult:
    text: str = ""                        # human sentence — always set, read by LLMs
    data: dict[str, Any] = field(...)     # keys must match output_schema exactly
    files: list[FileOutput] = field(...)
```

`BaseConnector` exposes:
- `connector_key`, `name`, `description`, `version`, `actions`, `credential_schema` — ClassVars
- `async connect(credentials)` — abstract, stores live client on `self`
- `async test_connection(credentials) -> bool` — abstract, never raises
- `async execute_action(action_key, params) -> ActionResult` — dispatches to `action_{key}`

---

## Connector Contract

Every connector in `openconn/connectors/{key}.py` must follow this exactly:

```python
from __future__ import annotations
from typing import Any
from ..base import ActionDefinition, ActionParam, ActionResult, BaseConnector
from ..registry import register_connector

@register_connector
class FooConnector(BaseConnector):
    connector_key = "foo"
    name = "Foo"
    description = "One sentence describing the service."
    version = "1.0.0"
    credential_schema = {"api_key": "API key from Foo dashboard → Settings → API"}
    actions = [
        ActionDefinition(
            key="do_thing",
            label="Do Thing",
            description="Does a thing.",
            params=[ActionParam(name="target", type="string", description="What to target.")],
            output_schema={"id": "ID of created resource", "url": "URL to view it"},
        ),
    ]

    _client: Any = None

    async def connect(self, credentials: dict[str, Any]) -> None:
        import foo_sdk   # SDK import goes HERE, never at module top level
        self._client = foo_sdk.Client(api_key=credentials["api_key"])

    async def test_connection(self, credentials: dict[str, Any]) -> bool:
        try:
            await self.connect(credentials)
            self._client.ping()
            return True
        except Exception:
            return False

    async def action_do_thing(self, target: str) -> ActionResult:
        from ..exceptions import ActionError
        try:
            r = self._client.do_thing(target)
        except Exception as e:
            raise ActionError(str(e)) from e
        return ActionResult(
            text=f"Did the thing on {target}.",
            data={"id": r.id, "url": r.url},
        )
```

**Hard rules:**
- SDK imports **always inside** `connect()` or `action_*` — never at module top
- `action_*` params match `ActionDefinition.params` exactly — no `**kwargs`
- `action_*` raises `ActionError` on failure — never raw exceptions
- `test_connection()` never raises — returns `False` on any failure
- `ActionResult.data` keys match `output_schema` keys exactly
- `ActionResult.text` is always a human sentence

---

## Test Pattern

**Tests are written before the implementation. Run them to confirm they fail, then implement.**

```python
# tests/connectors/test_foo.py
import pytest
from unittest.mock import MagicMock, patch
from openconn import ConnectorRegistry, ActionResult, ActionError

CREDENTIALS = {"api_key": "test-key"}

@pytest.fixture
def connector():
    return ConnectorRegistry.create("foo")

@pytest.fixture
def mock_client():
    with patch("openconn.connectors.foo.FooSDKClient") as mock_cls:
        client = MagicMock()
        mock_cls.return_value = client
        yield client

class TestConnect:
    async def test_stores_client(self, connector, mock_client):
        await connector.connect(CREDENTIALS)
        assert connector._client is not None

    async def test_connection_valid_creds(self, connector, mock_client):
        assert await connector.test_connection(CREDENTIALS) is True

    async def test_connection_invalid_creds(self, connector, mock_client):
        mock_client.ping.side_effect = Exception("unauthorized")
        assert await connector.test_connection(CREDENTIALS) is False

class TestDoThing:
    async def test_happy_path(self, connector, mock_client):
        mock_client.do_thing.return_value = MagicMock(id="123", url="https://foo.com/123")
        await connector.connect(CREDENTIALS)
        result = await connector.execute_action("do_thing", {"target": "bar"})
        assert isinstance(result, ActionResult)
        assert result.data["id"] == "123"
        assert result.text  # non-empty

    async def test_raises_action_error_on_failure(self, connector, mock_client):
        mock_client.do_thing.side_effect = Exception("not found")
        await connector.connect(CREDENTIALS)
        with pytest.raises(ActionError):
            await connector.execute_action("do_thing", {"target": "bar"})

class TestRegistry:
    def test_registered(self):
        assert "foo" in ConnectorRegistry.list()

    def test_has_expected_actions(self):
        cls = ConnectorRegistry.get("foo")
        assert {a.key for a in cls.actions} >= {"do_thing"}
```

**Test rules:**
- Mock at SDK client level — never mock connector methods directly
- `asyncio_mode = "auto"` in pyproject.toml — no `@pytest.mark.asyncio` needed
- Always cover: connect, test_connection (valid + invalid), every action (happy + error)
- Never make real API calls

---

## Adding a New Connector — Checklist

Follow this order exactly. Do not skip steps.

1. Add optional dep to `pyproject.toml` under `[project.optional-dependencies]` and to `all`
2. Write tests in `tests/connectors/test_{key}.py` — run them, confirm they fail
3. Create `openconn/connectors/{key}.py` — implement until all tests pass
4. Add `_try_import("openconn.connectors.{key}")` to `openconn/__init__.py`
5. Run `uv run pytest tests/connectors/test_{key}.py -v` — all green
6. Run `uv run ruff check openconn/connectors/{key}.py` — no errors
7. Update `docs/connectors.md` with credential schema + action table
8. Update the connector table in `README.md`

---

## Connector Catalogue

| Key | Extra | SDK | Status |
|---|---|---|---|
| `slack` | `[slack]` | `slack-sdk>=3.0` | planned |
| `google_drive` | `[google-drive]` | `google-api-python-client>=2.0` | planned |
| `github` | `[github]` | `PyGithub>=2.0` | planned |
| `gmail` | `[gmail]` | `google-api-python-client>=2.0` | planned |
| `google_sheets` | `[google-sheets]` | `google-api-python-client>=2.0` | planned |
| `notion` | `[notion]` | `notion-client>=2.0` | planned |
| `jira` | `[jira]` | `atlassian-python-api>=3.0` | planned |
| `linear` | `[linear]` | `httpx>=0.25` | planned |
| `airtable` | `[airtable]` | `pyairtable>=2.0` | planned |
| `discord` | `[discord]` | `httpx>=0.25` | planned |

Update `Status` to `done` once tests are green and docs are updated.

---

## Must-Follow Rules

- **Never import SDKs at module top level** — always inside `connect()` or `action_*`
- **Never raise raw exceptions from `action_*`** — always `raise ActionError(...) from e`
- **Never make real API calls in tests** — mock the SDK client
- **Never use bare `python` or `pip`** — always `uv run` / `uv add`
- **Never leave unused code** — if you replace something, delete the old version
- **Never use `**kwargs` in `action_*` signatures** — be explicit
- **Always write tests before implementation** — TDD, confirm red before green
- **Always update `docs/connectors.md` and `README.md`** when adding a connector
