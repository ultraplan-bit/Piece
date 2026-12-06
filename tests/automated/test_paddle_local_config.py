"""本地 PaddleOCR 配置、解析器选择和连接测试的离线回归。"""

import asyncio

import pytest

from indexing.settings import OcrSettings, get_pdf_parser
from indexing.services import config_service
from indexing.services.errors import BusinessError


def test_local_parser_uses_its_own_address_without_cloud_credentials():
    config = OcrSettings(provider="paddle_local")
    assert get_pdf_parser(config) == "paddle_local"
    config.paddle_local_base_url = "  "
    config.api_key = "configured-cloud-key"
    assert get_pdf_parser(config) == "local"
    config.provider = "paddle"
    assert get_pdf_parser(config) == "paddle"


def test_local_configuration_round_trip_and_secret_rotation(knowledge_base):
    patch = {"provider": "paddle_local", "paddle_local_base_url": "http://127.0.0.1:8899",
             "paddle_local_api_key": "local-secret", "paddle_local_timeout": 600,
             "payload": {"use_doc_unwarping": False}}
    result = config_service.update_config({"ocr": patch})
    assert result["requires_reindex"] == ["ocr"]
    assert result["config"]["ocr"]["paddle_local_api_key"] == "***"
    saved = config_service.get_saved_settings().ocr
    assert saved.paddle_local_api_key == "local-secret"
    assert saved.paddle_local_timeout == 600
    assert saved.paddle_local_base_url == patch["paddle_local_base_url"]
    assert saved.payload.to_payload()["useDocUnwarping"] is False
    assert saved.base_url == OcrSettings().base_url and saved.api_key == ""
    rotated = config_service.update_config({"ocr": {"paddle_local_api_key": "rotated-secret"}})
    assert rotated["requires_reindex"] == []


@pytest.mark.parametrize("patch", [
    {"paddle_local_base_url": "file:///tmp/ocr"},
    {"paddle_local_timeout": 0},
    {"paddle_local_timeout": -1},
])
def test_local_configuration_rejects_invalid_values(knowledge_base, patch):
    before = config_service.get_saved_settings()
    with pytest.raises(BusinessError) as caught:
        config_service.update_config({"ocr": {"provider": "paddle_local", **patch}})
    assert caught.value.code == "INVALID_CONFIG"
    assert config_service.get_saved_settings() == before


def test_local_settings_form_and_probe_allow_empty_token(knowledge_base, monkeypatch):
    from nicegui import ui
    from app.ui.handlers.settings_handlers import SettingsHandlers
    from app.ui.views import settings_view
    from indexing.services import paddle_local_client

    calls = []

    def probe(base_url, api_key, timeout):
        calls.append((base_url, api_key, timeout))
        return True, "connected"

    monkeypatch.setattr(paddle_local_client, "test_paddle_local_connection", probe)
    form = {}
    handlers = SettingsHandlers(form)
    handlers.init_settings_form()
    handlers.active_group = "ocr"
    form.update(ocr_provider="paddle_local", ocr_paddle_local_base_url="http://127.0.0.1:8899",
                ocr_paddle_local_api_key="", ocr_paddle_local_timeout=450)
    assert handlers.save_settings_form("ocr", notify=False)
    assert config_service.get_saved_settings().ocr.paddle_local_timeout == 450
    with ui.column() as container:
        settings_view._render_ocr_settings(form, handlers)
        label = ui.label()
        button = ui.button("test")
    keys = {element._props.get("data-setting-key") for element in container.descendants()}
    assert {"ocr_paddle_local_base_url", "ocr_paddle_local_api_key", "ocr_paddle_local_timeout"} <= keys
    asyncio.run(handlers.test_ocr_connection(label, button))
    assert handlers.test_results["ocr"]["ok"] is True
    assert "127.0.0.1:8899" in handlers.test_target("ocr", form)
    assert asyncio.run(config_service.test_config("ocr")) == {"component": "ocr", "available": True}
    assert calls == [("http://127.0.0.1:8899", "", 450.0)] * 2
