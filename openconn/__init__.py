from .base import ActionDefinition, ActionParam, ActionResult, BaseConnector, FileOutput
from .exceptions import (
    ActionError,
    ConnectorConnectionError,
    ConnectorError,
    ConnectorNotFoundError,
)
from .registry import ConnectorRegistry, register_connector

# Import connectors so they self-register on package import.
# Each import is guarded: if the optional dep is missing, skip silently.


def _try_import(module: str) -> None:
    try:
        __import__(module)
    except ImportError:
        pass


_try_import("openconn.connectors.slack")
_try_import("openconn.connectors.google_drive")

__all__ = [
    "ActionDefinition",
    "ActionParam",
    "ActionResult",
    "BaseConnector",
    "FileOutput",
    "ActionError",
    "ConnectorError",
    "ConnectorNotFoundError",
    "ConnectorConnectionError",
    "ConnectorRegistry",
    "register_connector",
]
