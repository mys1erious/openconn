# Contributing to openconn

Thanks for helping grow the connector catalogue.

## Setup

```bash
git clone https://github.com/mys1erious/openconn
cd openconn
uv sync --extra all --extra dev
uv run pytest tests/ -v   # should all pass
```

## Adding a connector

The full step-by-step guide is in [`docs/adding-a-connector.md`](docs/adding-a-connector.md).

Quick summary:
1. Pick an unbuilt connector from the roadmap in `README.md`
2. Add its optional dep to `pyproject.toml`
3. **Write tests first** in `tests/connectors/test_{key}.py` — run them, confirm they fail
4. Implement `openconn/connectors/{key}.py` until tests go green
5. Register it in `openconn/__init__.py`
6. Update `docs/connectors.md` and the `README.md` table
7. Open a PR

## Rules

- `uv` everywhere — never bare `python` or `pip`
- No top-level SDK imports in connector files (import inside `connect()` or `action_*`)
- `action_*` methods raise `ActionError`, never raw exceptions
- `test_connection()` never raises — returns `False` on failure
- No real API calls in tests — mock the SDK client
- No unused code

## Running checks

```bash
uv run pytest tests/ -v
uv run ruff check openconn/
uv run ruff format openconn/
```

All three must pass before opening a PR.
