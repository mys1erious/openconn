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
            raise ConnectorNotFoundError(
                f"No connector registered for key '{key}'. Available: {list(_REGISTRY)}"
            )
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
                                **(
                                    {"default_value": p.default_value}
                                    if p.default_value is not None
                                    else {}
                                ),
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
