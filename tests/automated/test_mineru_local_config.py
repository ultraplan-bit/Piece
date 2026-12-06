"""MinerU 本地 Tasks API 的配置和设置入口回归。"""

import asyncio

import pytest

from indexing import settings
from indexing.settings import OcrSettings, get_pdf_parser
from indexing.services import config_service
from indexing.services.errors import BusinessError


def test_local_selection_requires_only_local_address(monkeypatch):
    config = OcrSettings(provider="mineru_local")
    assert get_pdf_parser(config) == "mineru_local"
    monkeypatch.setattr(settings, "get_ocr_config", lambda: config)
    assert settings.get_parser_max_size() is None
    config.mineru_local_base_url = ""
    config.mineru_token = "cloud-token"
    config.api_key = "paddle-token"
    assert get_pdf_parser(config) == "local"
    config.provider = "mineru"
    assert get_pdf_parser(config) == "mineru"


def test_local_configuration_round_trip_and_secret_rotation(knowledge_base):
    patch = {
        "provider": "mineru_local", "mineru_local_base_url": "http://127.0.0.1:8899",
        "mineru_local_api_key": "local-secret", "mineru_local_timeout": 9000,
        "mineru_local_tier": "standard", "mineru_local_ocr_mode": "ocr",
    }
    result = config_service.update_config({"ocr": patch})
    assert result["requires_reindex"] == ["ocr"]
    assert result["config"]["ocr"]["mineru_local_api_key"] == "***"
    saved = config_service.get_saved_settings().ocr
    assert {key: getattr(saved, key) for key in patch} == patch
    assert saved.mineru_token == "" and saved.mineru_model_version == "vlm"
    rotated = config_service.update_config({"ocr": {"mineru_local_api_key": "rotated-secret"}})
    assert rotated["requires_reindex"] == []


@pytest.mark.parametrize("patch", [
    {"mineru_local_base_url": "file:///tmp/mineru"},
    {"mineru_local_timeout": 0},
    {"mineru_local_tier": "pipeline"},
    {"mineru_local_ocr_mode": "unknown"},
])
def test_invalid_local_configuration_preserves_saved_settings(knowledge_base, patch):
    before = config_service.get_saved_settings()
    with pytest.raises(BusinessError) as caught:
        config_service.update_config({"ocr": {"provider": "mineru_local", **patch}})
    assert caught.value.code == "INVALID_CONFIG"
    assert config_service.get_saved_settings() == before


def test_settings_form_and_probe_allow_empty_token(knowledge_base, monkeypatch):
    from nicegui import ui
    from app.ui.handlers.settings_handlers import SettingsHandlers
    from app.ui.views import settings_view
    from indexing.services import mineru_local_client

    calls = []

    def probe(base_url, api_key, timeout, tier, ocr_mode):
        calls.append((base_url, api_key, timeout, tier, ocr_mode))
        return True, "connected"

    monkeypatch.setattr(mineru_local_client, "test_mineru_local_connection", probe)
    form = {}
    handlers = SettingsHandlers(form)
    handlers.init_settings_form()
    handlers.active_group = "ocr"
    form.update(
        ocr_provider="mineru_local", ocr_mineru_local_base_url="http://127.0.0.1:8899",
        ocr_mineru_local_api_key="", ocr_mineru_local_timeout=450,
        ocr_mineru_local_tier="basic", ocr_mineru_local_ocr_mode="txt",
    )
    assert handlers.save_settings_form("ocr", notify=False)
    with ui.column() as container:
        settings_view._render_ocr_settings(form, handlers)
        label = ui.label()
        button = ui.button("test")
    try:
        keys = {element._props.get("data-setting-key") for element in container.descendants()}
        assert {f"ocr_mineru_local_{key}" for key in ("base_url", "api_key", "timeout", "tier", "ocr_mode")} <= keys
        asyncio.run(handlers.test_ocr_connection(label, button))
        assert handlers.test_results["ocr"]["ok"] is True
        assert "127.0.0.1:8899" in handlers.test_target("ocr", form)
        assert asyncio.run(config_service.test_config("ocr")) == {"component": "ocr", "available": True}
        assert calls == [("http://127.0.0.1:8899", "", 450.0, "basic", "txt")] * 2
    finally:
        container.delete()
