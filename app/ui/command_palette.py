"""macOS Spotlight / Obsidian 风格的居中磨砂命令面板。"""

import inspect
from typing import Callable

from nicegui import ui

from app.i18n import t


_WORKSPACE_COMMANDS = (
    ("files", "library_books", "files library 资料库 文档 文件"),
    ("wiki", "article", "wiki 知识页 笔记 markdown"),
    ("graph", "hub", "graph knowledge 图谱 知识图谱 关系"),
    ("zotero", "local_library", "zotero 文献 论文"),
    ("mcp_config", "settings_input_component", "mcp 配置 客户端 接入"),
    ("skills", "extension", "skill skills 导出 技能"),
    ("cloud_sync", "cloud_sync", "sync webdav 云同步 备份"),
    ("recall_test", "manage_search", "recall search 召回 检索 测试"),
    ("logs", "description", "logs 日志 诊断"),
    ("settings", "settings", "settings preferences 设置 偏好"),
)


def _match_terms(query: str, *fields: str) -> bool:
    terms = query.strip().casefold().split()
    if not terms:
        return True
    haystack = " ".join(part for part in fields if part).casefold()
    return all(term in haystack for term in terms)


def create_command_palette(
    *,
    state: dict,
    switch_view: Callable,
    open_file: Callable,
    file_handlers,
    toggle_navigation: Callable,
    set_theme: Callable,
):
    """创建挂载在当前页面根上的命令面板，返回打开函数。"""
    query_state = {"value": ""}

    async def run_item(callback):
        dialog.close()
        if callback is None:
            return
        result = callback()
        if inspect.isawaitable(result):
            await result

    def build_groups(query: str) -> list[tuple[str, list[dict]]]:
        q = (query or "").strip()
        groups: list[tuple[str, list[dict]]] = []

        # 资料库文档：有关键词时展示匹配项（最多 8 条），无关键词时展示最近 5 条
        files = state.get("files_data") or []
        doc_items = []
        limit = 8 if q else 5
        for item in files:
            filename = item.get("filename") or ""
            if _match_terms(q, filename):
                fid = item["id"]
                ext = filename.rsplit(".", 1)[-1].upper() if "." in filename else ""
                icon = {
                    "PDF": "picture_as_pdf",
                    "MD": "article",
                    "DOCX": "description",
                    "PPTX": "slideshow",
                    "XLSX": "table_chart",
                    "EPUB": "menu_book",
                }.get(ext, "insert_drive_file")
                doc_items.append({
                    "icon": icon,
                    "title": filename,
                    "meta": ext,
                    "action": lambda f=fid: open_file(f),
                })
                if len(doc_items) >= limit:
                    break

        # 工作区跳转
        ws_items = []
        for key, icon, aliases in _WORKSPACE_COMMANDS:
            label = t(f"sidebar.{key}")
            if _match_terms(q, label, aliases):
                ws_items.append({
                    "icon": icon,
                    "title": label,
                    "meta": "",
                    "action": lambda v=key: switch_view(v),
                })

        # 快捷操作
        action_specs = (
            ("add", t("command_palette.action_new_file"), "new file document 新建 文档",
             lambda: file_handlers.handle_create_file()),
            ("edit_note", t("command_palette.action_new_card"), "new card note 新建 卡片",
             lambda: file_handlers.handle_create_card()),
            ("file_upload", t("command_palette.action_upload"), "upload import 导入 上传 文件",
             lambda: file_handlers.open_file_picker()),
            ("view_sidebar", t("command_palette.action_toggle_sidebar"), "sidebar navigation 侧栏 导航 折叠",
             toggle_navigation),
            ("light_mode", t("command_palette.action_theme_light"), "theme light appearance 浅色 亮色 主题 外观",
             lambda: set_theme("light")),
            ("dark_mode", t("command_palette.action_theme_dark"), "theme dark appearance 深色 暗色 主题 外观",
             lambda: set_theme("dark")),
            ("palette", t("command_palette.action_theme_pink"), "theme pink appearance 粉色 少女粉 主题 外观",
             lambda: set_theme("pink")),
        )
        action_items = []
        for icon, title, aliases, callback in action_specs:
            if _match_terms(q, title, aliases):
                action_items.append({
                    "icon": icon,
                    "title": title,
                    "meta": "",
                    "action": callback,
                })

        if q:
            if doc_items:
                groups.append((t("command_palette.group_documents"), doc_items))
            if ws_items:
                groups.append((t("command_palette.group_workspaces"), ws_items))
            if action_items:
                groups.append((t("command_palette.group_actions"), action_items))
        else:
            if ws_items:
                groups.append((t("command_palette.group_workspaces"), ws_items[:6]))
            if doc_items:
                groups.append((t("command_palette.group_documents"), doc_items))
            if action_items:
                groups.append((t("command_palette.group_actions"), action_items))
        return groups

    with ui.dialog().classes("command-palette-dialog") as dialog:
        with ui.card().classes("command-palette-card theme-card gap-0"):
            with ui.row().classes("command-palette-input-row w-full items-center gap-2 flex-nowrap"):
                ui.icon("search", size="18px").classes("theme-text-muted shrink-0").props("aria-hidden=true")
                search_input = ui.input(
                    placeholder=t("command_palette.placeholder"),
                    on_change=lambda e: (query_state.update(value=e.value or ""), results_list.refresh()),
                ).props(
                    f'borderless dense autofocus autocomplete=off aria-label="{t("command_palette.placeholder")}"'
                ).classes("command-palette-input flex-1 min-w-0")
                ui.label("ESC").classes("kbd-chip shrink-0")

            with ui.scroll_area().classes("command-palette-scroll scroll-flush"):
                @ui.refreshable
                def results_list():
                    groups = build_groups(query_state["value"])
                    if not groups:
                        with ui.column().classes("command-palette-empty w-full items-center justify-center py-8 gap-2"):
                            ui.icon("search_off", size="28px").classes("theme-text-muted")
                            ui.label(t("command_palette.empty")).classes("text-xs theme-text-muted")
                        return
                    first = True
                    with ui.column().classes("command-palette-list w-full gap-0"):
                        for group_title, entries in groups:
                            ui.label(group_title).classes("command-palette-group-label")
                            for entry in entries:
                                active_attr = 'data-cp-active="true"' if first else 'data-cp-active="false"'
                                first = False
                                with ui.button(
                                    color=None,
                                    on_click=lambda _, cb=entry["action"]: run_item(cb),
                                ).props(
                                    f'flat dense no-caps no-ripple align=left data-cp-item="true" {active_attr}'
                                ).classes("command-palette-item w-full"):
                                    ui.icon(entry["icon"], size="16px").classes("command-palette-item-icon shrink-0").props("aria-hidden=true")
                                    ui.label(entry["title"]).classes("command-palette-item-title truncate flex-1 text-left")
                                    if entry["meta"]:
                                        ui.label(entry["meta"]).classes("command-palette-item-meta shrink-0")

                results_list()

            with ui.row().classes("command-palette-footer w-full items-center justify-between gap-3 flex-nowrap"):
                with ui.row().classes("items-center gap-3 flex-nowrap"):
                    with ui.row().classes("items-center gap-1 flex-nowrap"):
                        ui.label("↑↓").classes("kbd-chip")
                        ui.label(t("command_palette.footer_nav")).classes("text-xs theme-text-muted")
                    with ui.row().classes("items-center gap-1 flex-nowrap"):
                        ui.label("↵").classes("kbd-chip")
                        ui.label(t("command_palette.footer_run")).classes("text-xs theme-text-muted")
                with ui.row().classes("items-center gap-1 flex-nowrap"):
                    ui.label("ESC").classes("kbd-chip")
                    ui.label(t("command_palette.footer_close")).classes("text-xs theme-text-muted")

    # 键盘上下选择与回车执行在浏览器侧即时响应
    search_input.on("keydown", js_handler="""event => {
        if (event.isComposing) return;
        const card = event.target.closest('.command-palette-card');
        if (!card) return;
        const items = [...card.querySelectorAll('[data-cp-item="true"]')];
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault();
            if (!items.length) return;
            let idx = items.findIndex(el => el.dataset.cpActive === 'true');
            if (idx < 0) idx = 0;
            items.forEach(el => el.dataset.cpActive = 'false');
            idx = event.key === 'ArrowDown' ? (idx + 1) % items.length : (idx - 1 + items.length) % items.length;
            items[idx].dataset.cpActive = 'true';
            items[idx].scrollIntoView({block: 'nearest'});
        } else if (event.key === 'Enter') {
            event.preventDefault();
            const active = card.querySelector('[data-cp-item="true"][data-cp-active="true"]') || items[0];
            if (active) active.click();
        }
    }""")

    def open_palette():
        query_state["value"] = ""
        search_input.value = ""
        results_list.refresh()
        dialog.open()
        ui.run_javascript("""setTimeout(() => {
            const input = document.querySelector('.command-palette-input input');
            if (input) { input.focus(); input.select(); }
        }, 60)""")

    return open_palette
