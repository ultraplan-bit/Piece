"""各视图须填满可调分栏，不能保留旧固定宽度或把内容裁掉。"""
import pytest

playwright = pytest.importorskip("playwright.sync_api")
from test_collection_browser import gui_service  # noqa: F401
from app.i18n import t
from tree_browser_helpers import collection_row

FILES = t("sidebar.files")


def test_right_panel_layout(gui_service):
    service = gui_service
    expect = playwright.expect
    with playwright.sync_playwright() as automation:
        browser = automation.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900},
                                http_credentials={"username": "piece", "password": service["key"]})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(service["url"])
            expect(collection_row(page, service["root"])).to_be_visible(timeout=30000)
            for view in (FILES, "Wiki", "知识图谱", "MCP 配置", "Skill 导出", "Zotero 文献库"):
                expect(page.locator(".workspace-nav-item").get_by_text(view, exact=True)).to_be_visible()
            expect(page.locator(".workspace-integrations .sidebar-mcp-dot")).to_be_visible()
            for width in (1920, 1440, 850):
                page.set_viewport_size({"width": width, "height": 900})
                for view in (FILES, "Wiki", "知识图谱", "设置", "MCP 配置", "Skill 导出", "召回测试", "云同步", "日志"):
                    header = page.locator(".app-header")
                    if view in ("召回测试", "日志"):
                        header.locator(".app-tools").click()
                        page.get_by_role("menuitem", name=view, exact=True).click()
                        expect(page.locator(".q-menu")).not_to_be_visible()
                    elif view in (FILES, "Wiki", "知识图谱"):
                        page.locator(".workspace-primary").get_by_role("button", name=view, exact=True).click()
                    elif view in ("MCP 配置", "Skill 导出"):
                        page.locator(".workspace-integrations").get_by_role("button", name=view, exact=True).click()
                    else:
                        header.get_by_role("button", name=view, exact=True).click()
                    if view in (FILES, "Wiki", "知识图谱"):
                        expect(page.locator(".workspace-primary [aria-current=page]")).to_contain_text(view)
                    elif view in ("MCP 配置", "Skill 导出"):
                        expect(page.locator(".workspace-integrations [aria-current=page]")).to_contain_text(view)
                    expect(header.locator(".app-view-title")).to_contain_text(view)
                    if view == "设置":
                        page.get_by_text("基础设置", exact=True).first.click()
                        expect(page.get_by_text("主题模式", exact=True)).to_be_visible()
                    results = page.locator(".results-splitter")
                    middle = results.locator(":scope > .q-splitter__before")
                    if view == "日志":
                        expect(middle).to_be_hidden()
                    else:
                        expect(middle.locator(":scope > :first-child")).to_be_visible()
                    expect(results.locator(".workspace-content > :first-child")).to_be_visible()
                    layout = page.evaluate("""() => {
                        const splitter = document.querySelector('.results-splitter');
                        const before = splitter.querySelector(':scope > .q-splitter__before');
                        const after = splitter.querySelector(':scope > .q-splitter__after');
                        const left = before.firstElementChild?.getBoundingClientRect();
                        const right = after.firstElementChild.firstElementChild.getBoundingClientRect();
                        return {middle: before.clientWidth, middleContent: left?.width,
                                right: after.clientWidth, rightContent: right.width, full: splitter.clientWidth,
                                height: after.clientHeight, contentHeight: right.height};
                    }""")
                    navigation = page.locator(".workspace-splitter").first.locator(":scope > .q-splitter__before")
                    expect(navigation).to_have_css("width", "160px")
                    if view == "日志":
                        assert layout["middle"] == 0 and layout["right"] == layout["full"], (view, width, layout)
                    else:
                        expected_width = {FILES: 320, "Wiki": 320, "知识图谱": 320, "设置": 220, "召回测试": 300}.get(view, 240)
                        assert abs(layout["middle"] - expected_width) <= 1, (view, width, layout)
                        assert abs(layout["middle"] - layout["middleContent"]) <= 1, (view, width, layout)
                    assert abs(layout["right"] - layout["rightContent"]) <= 1, (view, width, layout)
                    assert abs(layout["height"] - layout["contentHeight"]) <= 1, (view, width, layout)
                    page.screenshot(path=str(service["path"] / f"layout-{width}-{view}.png"))
            # 像素初始宽度不影响拖动；资料库 / Wiki / 知识图谱共享中栏宽度，其余工具视图独立记忆。
            page.locator(".workspace-primary").get_by_role("button", name="Wiki", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("Wiki")
            splitter = page.locator(".workspace-splitter").last
            before = splitter.locator(":scope > .q-splitter__before")
            expect(before).to_have_css("width", "320px")
            separator = splitter.locator(":scope > .q-splitter__separator").bounding_box()
            assert separator is not None
            x, y = separator["x"] + separator["width"] / 2, separator["y"] + separator["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + 60, y, steps=5)
            page.mouse.up()
            page.wait_for_function("""() => {
                const pane = [...document.querySelectorAll('.workspace-splitter')].at(-1)
                    .querySelector(':scope > .q-splitter__before');
                return Math.abs(pane.clientWidth - 380) <= 1;
            }""")
            page.locator(".workspace-primary").get_by_role("button", name="知识图谱", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("知识图谱")
            expect(before).to_have_css("width", "380px")
            page.locator(".workspace-primary").get_by_role("button", name=FILES, exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text(FILES)
            expect(before).to_have_css("width", "380px")
            header.get_by_role("button", name="设置", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("设置")
            expect(before).to_have_css("width", "220px")
            page.locator(".workspace-primary").get_by_role("button", name="Wiki", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("Wiki")
            expect(before).to_have_css("width", "380px")
            page.set_viewport_size({"width": 1920, "height": 900})
            expect(before).to_have_css("width", "380px")
            # 目录按钮只把焦点移回浏览区；阅读与切换工作区都不会收起目录。
            for view, other, width, other_width in (
                ("Wiki", "知识图谱", 380, 380),
                ("知识图谱", FILES, 380, 380),
                (FILES, "Wiki", 380, 380),
            ):
                page.locator(".workspace-primary").get_by_role("button", name=view, exact=True).click()
                expect(header.locator(".app-view-title")).to_have_text(view)
                # 标题可先于内容更新；只点击目标工作区中的控件，避免命中即将卸载的旧按钮。
                toolbar, catalog_name = {
                    "Wiki": (".wiki-workbench > .workspace-toolbar", "wiki"),
                    "知识图谱": (".graph-header", "graph"),
                    FILES: (".reader-toolbar", "files"),
                }[view]
                catalog = page.locator(f'[data-catalog="{catalog_name}"]')
                expect(catalog).to_be_visible()
                focus = page.locator(toolbar).get_by_role("button", name="定位目录", exact=True)
                expect(focus).to_have_count(1)
                expect(before).to_have_css("width", f"{width}px")
                focus.click()
                expect(before).to_have_css("width", f"{width}px")
                expect(catalog.locator(":focus"), f"{view} 目录获得焦点").to_have_count(1)
                page.locator(".workspace-primary").get_by_role("button", name=other, exact=True).click()
                expect(header.locator(".app-view-title")).to_have_text(other)
                expect(before).to_have_css("width", f"{other_width}px")
                page.locator(".workspace-primary").get_by_role("button", name=view, exact=True).click()
                expect(header.locator(".app-view-title")).to_have_text(view)
                expect(before).to_have_css("width", f"{width}px")
            # 重载页面也保留用户调过的共享目录宽度，而不是退回默认值或收起。
            page.wait_for_function("""() => Object.keys(localStorage).some(key => {
                if (!key.startsWith('piece.workspace.v1.')) return false;
                const w = JSON.parse(localStorage[key]).widths;
                return w.files === 380 && w.wiki === 380 && w.graph === 380;
            })""")
            page.reload()
            expect(page.locator(".library-catalog")).to_be_visible(timeout=30000)
            expect(page.locator(".results-splitter > .q-splitter__before")).to_have_css("width", "380px")
            page.locator(".workspace-primary").get_by_role("button", name="Wiki", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("Wiki")
            expect(page.locator(".results-splitter > .q-splitter__before")).to_have_css("width", "380px")
            page.locator(".workspace-primary").get_by_role("button", name="知识图谱", exact=True).click()
            expect(header.locator(".app-view-title")).to_have_text("知识图谱")
            expect(page.locator(".results-splitter > .q-splitter__before")).to_have_css("width", "380px")
            assert not errors, errors
        finally:
            page.screenshot(path=str(service["path"] / "right-final.png"))
            print("Right panel screenshots:", service["path"])
            browser.close()
