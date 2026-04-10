import pytest
from openconn.base import ActionDefinition, ActionParam, ActionResult, BaseConnector, FileOutput


class TestActionParam:
    def test_required_fields(self):
        p = ActionParam(name="channel", type="string")
        assert p.name == "channel"
        assert p.type == "string"
        assert p.required is True

    def test_optional_fields(self):
        p = ActionParam(
            name="limit",
            type="integer",
            required=False,
            description="Max items",
            placeholder="50",
            default_value=50,
        )
        assert p.required is False
        assert p.description == "Max items"
        assert p.placeholder == "50"
        assert p.default_value == 50


class TestActionDefinition:
    def test_basic_instantiation(self):
        ad = ActionDefinition(key="send_message", label="Send Message", description="Sends a msg.")
        assert ad.key == "send_message"
        assert ad.label == "Send Message"
        assert ad.params == []
        assert ad.output_schema == {}
        assert ad.destructive is False
        assert ad.files_mode is None

    def test_with_params_and_schema(self):
        ad = ActionDefinition(
            key="upload_file",
            label="Upload File",
            description="Uploads a file.",
            params=[ActionParam(name="content", type="string")],
            output_schema={"file_id": "ID of the uploaded file"},
            destructive=False,
            files_mode="upload",
        )
        assert len(ad.params) == 1
        assert "file_id" in ad.output_schema
        assert ad.files_mode == "upload"


class TestActionResult:
    def test_defaults(self):
        r = ActionResult()
        assert r.text == ""
        assert r.data == {}
        assert r.files == []

    def test_with_values(self):
        r = ActionResult(text="Done.", data={"id": "123"}, files=[])
        assert r.text == "Done."
        assert r.data["id"] == "123"


class TestFileOutput:
    def test_instantiation(self):
        f = FileOutput(filename="report.pdf", content=b"binary", content_type="application/pdf")
        assert f.filename == "report.pdf"
        assert f.content == b"binary"
        assert f.content_type == "application/pdf"

    def test_default_content_type(self):
        f = FileOutput(filename="data.bin", content=b"")
        assert f.content_type == "application/octet-stream"


class TestBaseConnector:
    def test_cannot_instantiate_directly(self):
        with pytest.raises(TypeError):
            BaseConnector()  # type: ignore[abstract]
