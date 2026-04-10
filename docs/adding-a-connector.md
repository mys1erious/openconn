# Adding a New Connector

Follow this order exactly. Do not skip steps.

## Checklist

### 1. Register the optional dependency

Add the SDK to `pyproject.toml` under `[project.optional-dependencies]`:

```toml
myservice = ["myservice-sdk>=1.0"]
```

Also add it to the `all` list so `uv sync --extra all` picks it up.

### 2. Write tests first — confirm they fail

Create `tests/connectors/test_{key}.py`. Follow the test pattern from `CLAUDE.md`:

```python
import pytest
from unittest.mock import MagicMock, patch
from openconn import ConnectorRegistry, ActionResult, ActionError

CREDENTIALS = {"api_key": "test-key"}

@pytest.fixture
def connector():
    return ConnectorRegistry.create("myservice")

@pytest.fixture
def mock_client():
    with patch("openconn.connectors.myservice.MyServiceClient") as mock_cls:
        client = MagicMock()
        mock_cls.return_value = client
        yield client
```

Cover every action: happy path + error path. Cover `connect` and `test_connection` (valid + invalid credentials).

Run: `uv run pytest tests/connectors/test_myservice.py -v` — all should **fail** at this point.

### 3. Implement the connector

Create `openconn/connectors/{key}.py`:

```python
from __future__ import annotations
from typing import Any
from ..base import ActionDefinition, ActionParam, ActionResult, BaseConnector
from ..registry import register_connector

try:
    from myservice_sdk import MyServiceClient
except ImportError:
    MyServiceClient = None  # type: ignore[assignment,misc]

@register_connector
class MyServiceConnector(BaseConnector):
    connector_key = "myservice"
    name = "My Service"
    description = "One sentence describing the service."
    version = "1.0.0"
    credential_schema = {"api_key": "API key from My Service dashboard → Settings → API"}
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
        self._client = MyServiceClient(api_key=credentials["api_key"])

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
- Module-level SDK import wrapped in `try/except ImportError` (so the module loads even without the optional dep, and `patch()` can target it in tests)
- `action_*` raises `ActionError` — never raw exceptions
- `test_connection()` never raises — returns `False` on any failure
- `ActionResult.data` keys must match `output_schema` keys exactly
- `ActionResult.text` is always a human sentence

### 4. Register in `__init__.py`

Add the guarded import to `openconn/__init__.py`:

```python
_try_import("openconn.connectors.myservice")
```

### 5. Run tests — all green

```bash
uv run pytest tests/connectors/test_myservice.py -v
```

All tests must pass.

### 6. Lint

```bash
uv run ruff check openconn/connectors/myservice.py
uv run ruff format openconn/connectors/myservice.py
```

No errors.

### 7. Update `docs/connectors.md`

Add a section with:
- Credential schema (code block)
- Action table listing all actions, their params, and output keys

### 8. Update `README.md`

Add the connector to the support table, changing the status from `soon` to `done`.
