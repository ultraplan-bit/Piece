"""命令面板与 Mac 桌面工具栏回归验证。"""

import pytest
from nicegui import ui

from app.i18n import t
from app.ui.command_palette import _match_terms, create_command_palette

try:
    from test_collection_browser import gui_service  # noqa: F401
except pytest.skip.Exception:
    pass


def test_command_palette_term_matching():
    assert _match_terms("", "资料库")
    assert _match_terms("wiki", "Wiki", "知识页")
    assert _match_terms("深色 主题", "切换到深色外观", "theme dark 主题")
    assert not _match_terms("zotero graph", "Wiki", "知识页")


def test_command_palette_constructs_and_opens():
    state = {"files_data": [{"id": 1, "filename": "架构笔记.md"}]}
    called = []
    with ui.column() as container:
        open_palette = create_command_palette(
            state=state,
            switch_view=lambda v: called.append(("view", v)),
            open_file=lambda fid: called.append(("file", fid)),
            file_handlers=type("FH", (), {
                "handle_create_file": lambda self: called.append(("new_file",)),
                "handle_create_card": lambda self: called.append(("new_card",)),
                "open_file_picker": lambda self: called.append(("upload",)),
            })(),
            toggle_navigation=lambda: called.append(("nav",)),
            set_theme=lambda theme: called.append(("theme", theme)),
            open_wiki_page=lambda pid: called.append(("wiki", pid)),
            open_setting_field=lambda g, f: called.append(("setting", g, f)),
            search_content=lambda q: called.append(("content", q)),
        )
        assert callable(open_palette)
        assert any("command-palette-card" in el.classes for el in container.descendants())
    container.delete()


def test_infer_error_setting_group_and_embedding_readiness(monkeypatch):
    from types import SimpleNamespace
    from app.ui.components import infer_error_setting_group, is_embedding_ready

    assert infer_error_setting_group("401 Unauthorized: invalid api_key for embedding") == "embedding"
    assert infer_error_setting_group("MinerU layout-parsing timeout") == "ocr"
    assert infer_error_setting_group("LibreOffice soffice not found") == "office"
    assert infer_error_setting_group("random unknown failure") is None

    monkeypatch.setattr(
        "indexing.settings.get_settings",
        lambda: SimpleNamespace(embedding=SimpleNamespace(base_url="https://api.siliconflow.cn/v1", api_key="", model="BAAI/bge-m3")),
    )
    assert is_embedding_ready() == (False, "BAAI/bge-m3")

    monkeypatch.setattr(
        "indexing.settings.get_settings",
        lambda: SimpleNamespace(embedding=SimpleNamespace(base_url="http://127.0.0.1:11434/v1", api_key="", model="bge-m3")),
    )
    assert is_embedding_ready() == (True, "bge-m3")


def test_onboarding_and_reader_outline_and_refs_render(knowledge_base, monkeypatch):
    from types import SimpleNamespace
    from app.ui.handlers.chunk_handlers import ChunkHandlers
    from app.ui.handlers.file_handlers import FileHandlers
    from app.ui.views.files_view import render_files_right

    monkeypatch.setattr(
        "indexing.settings.get_settings",
        lambda: SimpleNamespace(embedding=SimpleNamespace(base_url="https://api.siliconflow.cn/v1", api_key="", model="BAAI/bge-m3")),
    )
    state = {
        "selected_file_id": None, "search_keyword": "", "files_data": [], "file_total": 0,
        "filtered_files": [], "chunks_data": [], "chunk_page": 1, "chunk_page_size": 50,
        "source_pane_open": False, "source_page": None, "file_reading_mode": "reading",
    }
    refs = {
        "open_settings": lambda _g: None,
        "open_mcp_config": lambda: None,
        "open_skills": lambda: None,
        "wiki_references": lambda _fid: None,
        "graph_references": lambda _fid: None,
        "return_knowledge": lambda: None,
    }
    fh = FileHandlers(state, refs)
    ch = ChunkHandlers(state, refs, lambda: None)
    with ui.column() as empty_container:
        render_files_right(state, refs, ch, fh)
        assert any("onboarding-panel" in el.classes for el in empty_container.descendants())
    empty_container.delete()

    state.update(
        selected_file_id=1,
        files_data=[{"id": 1, "filename": "paper.pdf", "status": "completed"}],
        chunks_data=[{"id": 10, "doc_title": "1. 引言", "chunk_text": "正文内容", "heading_path": "第一章 > 1. 引言"}],
        total_chunks=1,
        file_ref_counts={1: {"wiki": 2, "graph": 1}},
        knowledge_return=True,
        knowledge_return_view="wiki",
    )
    with ui.column() as reader_container:
        render_files_right(state, refs, ch, fh)
        buttons = [el for el in reader_container.descendants() if isinstance(el, ui.button)]
        assert any(b._props.get("aria-label") == t("library.outline") for b in buttons)
        assert any("reader-ref-badge" in b.classes for b in buttons)
        assert any("reader-return-btn" in b.classes and b.text == t("wiki.return") for b in buttons)
    reader_container.delete()


def test_command_palette_and_reader_toolbar_in_browser(request):
    playwright = pytest.importorskip("playwright.sync_api")
    if not request.config.getoption("--run-browser", default=False):
        pytest.skip("需要 --run-browser")

    service = request.getfixturevalue("gui_service")
    expect = playwright.expect
    with playwright.sync_playwright() as automation:
        browser = automation.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            http_credentials={"username": "piece", "password": service["key"]},
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(service["url"])
            expect(page.locator(".library-catalog")).to_be_visible(timeout=30000)

            # 选中一个文档后检查阅读栏右上角所有按钮互不重叠
            page.locator('[data-catalog="files"] .resource-file-row, [data-catalog="files"] .library-row').first.click()
            expect(page.locator(".library-reader-title")).not_to_have_text(t("library.preview_title"))
            toolbar_boxes = page.evaluate("""() => {
                const bar = document.querySelector('.reader-toolbar');
                if (!bar) return [];
                return [...bar.querySelectorAll('button')].filter(b => b.getBoundingClientRect().width > 0).map(b => {
                    const r = b.getBoundingClientRect();
                    return {label: b.getAttribute('aria-label') || b.innerText.trim(), left: r.left, right: r.right, top: r.top, bottom: r.bottom};
                });
            }""")
            for idx in range(len(toolbar_boxes) - 1):
                a, b = toolbar_boxes[idx], toolbar_boxes[idx + 1]
                assert a["right"] <= b["left"] + 1, f"Toolbar overlap: {a} vs {b}"
            broken_icons = page.evaluate("""() => [...document.querySelectorAll('.reader-toolbar .q-icon')]
                .filter(el => el.getBoundingClientRect().width > 36)
                .map(el => [el.textContent, el.getBoundingClientRect().width])""")
            assert not broken_icons, broken_icons

            # 右键菜单不能出现横向滚动条
            first_row = page.locator('[data-catalog="files"] .resource-file-row, [data-catalog="files"] .library-row').first
            first_row.click(button="right")
            ctx_menu = page.locator(".q-menu").last
            expect(ctx_menu).to_be_visible()
            menu_overflow = ctx_menu.evaluate("el => ({sw: el.scrollWidth, cw: el.clientWidth})")
            assert menu_overflow["sw"] <= menu_overflow["cw"] + 1, menu_overflow
            page.screenshot(path=str(service["path"] / "context-menu-light.png"))
            page.keyboard.press("Escape")
            expect(ctx_menu).not_to_be_visible()

            # 浏览器模式下默认隐藏桌面窗口三键；开启 desktopWindow 标记后正常显示且无重叠
            expect(page.locator(".window-controls-host")).not_to_be_visible()
            page.evaluate("() => { document.documentElement.dataset.desktopWindow = 'true'; }")
            expect(page.locator(".window-controls-host")).to_be_visible()
            expect(page.locator(".win-ctrl-btn")).to_have_count(3)
            page.screenshot(path=str(service["path"] / "desktop-chrome-light.png"))
            page.evaluate("() => { delete document.documentElement.dataset.desktopWindow; }")

            # Ctrl+P 打开居中磨砂命令面板，搜索并回车跳转 Wiki
            page.evaluate("document.activeElement?.blur()")
            page.keyboard.press("Control+p")
            palette = page.locator(".command-palette-card")
            expect(palette).to_be_visible()
            card_box = palette.bounding_box()
            assert card_box["y"] >= 40, card_box
            page.screenshot(path=str(service["path"] / "command-palette-light.png"))

            palette_input = palette.locator("input")
            palette_input.fill("Wiki")
            expect(palette.locator('[data-cp-item="true"]').first).to_contain_text("Wiki")
            palette_input.press("Enter")
            expect(palette).not_to_be_visible()
            expect(page.locator(".app-header .app-view-title")).to_have_text(t("sidebar.wiki"))

            # 通过命令面板切换到深色主题后再打开命令面板截图
            page.keyboard.press("Control+p")
            expect(palette).to_be_visible()
            palette_input = palette.locator("input")
            palette_input.fill(t("command_palette.action_theme_dark"))
            expect(palette.locator('[data-cp-item="true"]').first).to_contain_text(t("command_palette.action_theme_dark"))
            palette_input.press("Enter")
            expect(palette).not_to_be_visible()
            page.wait_for_function("() => document.body.classList.contains('body--dark')")

            page.keyboard.press("Control+p")
            expect(palette).to_be_visible()
            palette_input = palette.locator("input")
            palette_input.fill("端口")
            expect(palette.get_by_text(t("command_palette.group_settings"), exact=True)).to_be_visible()
            expect(palette.get_by_text(t("command_palette.group_content_search"), exact=True)).to_be_visible()
            page.screenshot(path=str(service["path"] / "command-palette-dark.png"))
            page.keyboard.press("Escape")
            expect(palette).not_to_be_visible()

            # 切回浅色并检查 MCP 设置展开区的对齐
            page.locator("[data-open-settings]").click()
            page.get_by_role("button", name=t("settings_appearance.theme_light"), exact=True).click()
            page.locator('[data-settings-category="mcp"]').click()
            expect(page.locator('[data-settings-group="mcp"]')).to_be_visible()
            page.locator('[data-settings-expansion="mcp-retrieval"] .q-item').first.click()
            expect(page.locator('[data-settings-expansion="mcp-retrieval"] [data-setting-key="mcp_api_key"]')).to_be_visible()
            page.screenshot(path=str(service["path"] / "mcp-settings-aligned.png"))

            assert not errors, errors
        finally:
            print("Command palette screenshots:", service["path"])
            browser.close()
