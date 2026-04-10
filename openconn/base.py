from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class ActionParam:
    name: str
    type: str  # "string" | "integer" | "boolean" | "object" | "array"
    required: bool = True
    description: str = ""
    placeholder: str = ""
    default_value: Any = None


@dataclass
class ActionDefinition:
    key: str  # snake_case, e.g. "send_message"
    label: str  # human-readable, e.g. "Send Message"
    description: str
    params: list[ActionParam] = field(default_factory=list)
    output_schema: dict[str, str] = field(default_factory=dict)  # key -> type description
    # Optional flags
    destructive: bool = False  # marks write/delete actions
    files_mode: str | None = None  # "upload" if action accepts file bytes


@dataclass
class FileOutput:
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


@dataclass
class ActionResult:
    text: str = ""  # human-readable summary of what happened
    data: dict[str, Any] = field(default_factory=dict)  # structured output
    files: list[FileOutput] = field(default_factory=list)


class BaseConnector(ABC):
    """All connectors extend this."""

    connector_key: ClassVar[str]  # unique slug, e.g. "slack"
    name: ClassVar[str]  # display name, e.g. "Slack"
    description: ClassVar[str]
    version: ClassVar[str]  # semver, e.g. "1.0.0"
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
