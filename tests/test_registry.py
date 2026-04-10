import pytest
from openconn import ConnectorRegistry
from openconn.exceptions import ConnectorNotFoundError
from openconn.base import ActionResult, BaseConnector
from openconn.registry import register_connector


class TestConnectorRegistryGet:
    def test_raises_for_unknown_key(self):
        with pytest.raises(ConnectorNotFoundError):
            ConnectorRegistry.get("nonexistent_connector_xyz")

    def test_error_message_includes_key(self):
        with pytest.raises(ConnectorNotFoundError, match="nonexistent_connector_xyz"):
            ConnectorRegistry.get("nonexistent_connector_xyz")


class TestConnectorRegistryList:
    def test_returns_list(self):
        result = ConnectorRegistry.list()
        assert isinstance(result, list)

    def test_registered_connectors_in_list(self):
        # slack and google_drive should be registered (deps installed)
        keys = ConnectorRegistry.list()
        assert "slack" in keys
        assert "google_drive" in keys


class TestConnectorRegistryAllDefinitions:
    def test_returns_dict(self):
        result = ConnectorRegistry.all_definitions()
        assert isinstance(result, dict)

    def test_contains_registered_keys(self):
        result = ConnectorRegistry.all_definitions()
        assert "slack" in result
        assert "google_drive" in result

    def test_definition_shape(self):
        result = ConnectorRegistry.all_definitions()
        defn = result["slack"]
        assert "name" in defn
        assert "description" in defn
        assert "version" in defn
        assert "credential_schema" in defn
        assert "actions" in defn
        assert isinstance(defn["actions"], list)


class TestRegisterConnectorDecorator:
    def test_registers_by_connector_key(self):
        @register_connector
        class _TestConnector(BaseConnector):
            connector_key = "test_connector_abc"
            name = "Test"
            description = "A test connector."
            version = "1.0.0"
            credential_schema = {}
            actions = []

            async def connect(self, credentials):
                pass

            async def test_connection(self, credentials) -> bool:
                return True

            async def action_do_thing(self) -> ActionResult:
                return ActionResult(text="done", data={})

        assert "test_connector_abc" in ConnectorRegistry.list()
        retrieved = ConnectorRegistry.get("test_connector_abc")
        assert retrieved is _TestConnector

    def test_create_returns_instance(self):
        instance = ConnectorRegistry.create("slack")
        from openconn.base import BaseConnector
        assert isinstance(instance, BaseConnector)
