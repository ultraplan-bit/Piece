"""macOS Spotlight / Obsidian 风格的居中磨砂命令面板。"""

import asyncio
import inspect
import logging
from typing import Callable

from nicegui import run, ui

from app.i18n import t

logger = logging.getLogger(__name__)


_WORKSPACE_COMMANDS = (
    ("files", "library_books", "files library 资料库 文档 文件"),
    ("wiki", "article", "wiki 知识页 笔记 markdown"),
    ("graph", "hub", "graph knowledge 图谱 知识图谱 关系"),
    ("zotero", "local_library", "zotero 文献 论文"),
    ("mcp_config", "settings_input_component", "mcp 配置 客户端 接入"),
    ("skills", "extension", "skill skills 导出 技能"),
    ("cloud_sync", "cloud_sync", "sync webdav 云同步 备份"),
    ("recall_test", "manage_search", "recall search 召回 检索 内容 搜索 测试"),
    ("logs", "description", "logs 日志 诊断"),
    ("settings", "settings", "settings preferences 设置 偏好"),
)

_EXT_ICONS = {
    "PDF": "picture_as_pdf",
    "MD": "article",
    "DOCX": "description",
    "PPTX": "slideshow",
    "XLSX": "table_chart",
    "EPUB": "menu_book",
}


def _match_terms(query: str, *fields: str) -> bool:
    terms = query.strip().casefold().split()
    if not terms:
        return True
    haystack = " ".join(part for part in fields if part).casefold()
    return all(term in haystack for term in terms)


def _doc_entry(item: dict, open_file: Callable) -> dict:
    filename = item.get("filename") or ""
    fid = item["id"]
    ext = filename.rsplit(".", 1)[-1].upper() if "." in filename else ""
    return {
        "icon": _EXT_ICONS.get(ext, "insert_drive_file"),
        "title": filename,
        "meta": ext,
        "action": lambda f=fid: open_file(f),
    }


def _query_remote(query: str, *, include_wiki: bool) -> dict:
    """在后台线程执行全库文件名与 Wiki 页面检索；库未就绪时静默降级。"""
    files = []
    wiki_pages = []
    try:
        from indexing.services import file_service
        page = file_service.get_files_list_paginated(limit=8, offset=0, name=query)
        files = page.get("files") or []
    except Exception as exc:
        logger.debug("命令面板全库文档检索跳过 (%s)", type(exc).__name__)
    if include_wiki:
        try:
            from indexing.services import wiki_service
            result = wiki_service.search_pages(query=query, limit=5, offset=0)
            wiki_pages = result.get("pages") or []
        except Exception as exc:
            logger.debug("命令面板 Wiki 检索跳过 (%s)", type(exc).__name__)
    return {"files": files, "wiki_pages": wiki_pages}


def create_command_palette(
    *,
    state: dict,
    switch_view: Callable,
    open_file: Callable,
    file_handlers,
    toggle_navigation: Callable,
    set_theme: Callable,
    open_wiki_page: Callable | None = None,
    open_setting_field: Callable | None = None,
    search_content: Callable | None = None,
):
    """创建挂载在当前页面根上的命令面板，返回打开函数。"""
    query_state = {"value": "", "generation": 0, "remote_query": "", "remote_files": [], "remote_wiki": []}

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

        # 资料库文档：有服务端全库结果优先合并，否则回退当前已加载页
        doc_items = []
        seen_doc_ids = set()
        limit = 8 if q else 5
        if q and query_state["remote_query"] == q:
            for item in query_state["remote_files"]:
                if item["id"] not in seen_doc_ids:
                    seen_doc_ids.add(item["id"])
                    doc_items.append(_doc_entry(item, open_file))
                    if len(doc_items) >= limit:
                        break
        if len(doc_items) < limit:
            for item in state.get("files_data") or []:
                filename = item.get("filename") or ""
                if item["id"] not in seen_doc_ids and _match_terms(q, filename):
                    seen_doc_ids.add(item["id"])
                    doc_items.append(_doc_entry(item, open_file))
                    if len(doc_items) >= limit:
                        break

        # Wiki 知识页（异步检索回填）
        wiki_items = []
        if q and open_wiki_page is not None and query_state["remote_query"] == q:
            wiki_cb = open_wiki_page
            for page in query_state["remote_wiki"][:5]:
                pid = page["id"]
                wiki_items.append({
                    "icon": "article",
                    "title": page.get("title") or t("wiki.untitled"),
                    "meta": t("sidebar.wiki"),
                    "action": lambda p=pid, fn=wiki_cb: fn(p),
                })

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

        # 设置项直达（仅在输入关键词时展示，避免空输入刷屏）
        setting_items = []
        if q and open_setting_field is not None:
            setting_cb = open_setting_field
            try:
                from app.ui.views.settings_view import search_settings
                for match in search_settings(q)[:5]:
                    group_key, field_key = match["group"], match["key"]
                    setting_items.append({
                        "icon": "tune",
                        "title": match["label"],
                        "meta": match["category"],
                        "action": lambda g=group_key, f=field_key, fn=setting_cb: fn(g, f),
                    })
            except Exception as exc:
                logger.debug("命令面板设置检索跳过 (%s)", type(exc).__name__)

        # 快捷操作
        action_specs = (
            ("add", t("command_palette.action_new_file"), "new file document 新建 文档",
             lambda: file_handlers.handle_create_file()),
            ("edit_note", t("command_palette.action_new_card"), "new card note 新建 卡片 笔记",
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

        # 全文与语义内容检索入口（输入任意关键词时总提供）
        content_items = []
        if q and search_content is not None:
            content_cb = search_content
            content_items.append({
                "icon": "manage_search",
                "title": t("command_palette.search_content_entry", query=q),
                "meta": t("files.search_content_btn"),
                "action": lambda text=q, fn=content_cb: fn(text),
            })

        if q:
            if doc_items:
                groups.append((t("command_palette.group_documents"), doc_items))
            if wiki_items:
                groups.append((t("command_palette.group_wiki"), wiki_items))
            if ws_items:
                groups.append((t("command_palette.group_workspaces"), ws_items))
            if setting_items:
                groups.append((t("command_palette.group_settings"), setting_items))
            if action_items:
                groups.append((t("command_palette.group_actions"), action_items))
            if content_items:
                groups.append((t("command_palette.group_content_search"), content_items))
        else:
            if ws_items:
                groups.append((t("command_palette.group_workspaces"), ws_items[:6]))
            if doc_items:
                groups.append((t("command_palette.group_documents"), doc_items))
            if action_items:
                groups.append((t("command_palette.group_actions"), action_items))
        return groups

    async def on_query_change(event):
        q = (event.value or "").strip()
        query_state["value"] = event.value or ""
        query_state["generation"] += 1
        generation = query_state["generation"]
        results_list.refresh()
        if not q:
            query_state["remote_query"] = ""
            query_state["remote_files"] = []
            query_state["remote_wiki"] = []
            return
        await asyncio.sleep(0.12)
        if generation != query_state["generation"] or not dialog.value:
            return
        remote = await run.io_bound(_query_remote, q, include_wiki=open_wiki_page is not None)
        if generation != query_state["generation"] or not dialog.value:
            return
        query_state["remote_query"] = q
        query_state["remote_files"] = remote["files"]
        query_state["remote_wiki"] = remote["wiki_pages"]
        results_list.refresh()

    with ui.dialog().classes("command-palette-dialog") as dialog:
        with ui.card().classes("command-palette-card theme-card gap-0"):
            with ui.row().classes("command-palette-input-row w-full items-center gap-2 flex-nowrap"):
                ui.icon("search", size="18px").classes("theme-text-muted shrink-0").props("aria-hidden=true")
                search_input = ui.input(
                    placeholder=t("command_palette.placeholder"),
                    on_change=on_query_change,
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
        query_state["generation"] += 1
        query_state["remote_query"] = ""
        query_state["remote_files"] = []
        query_state["remote_wiki"] = []
        search_input.value = ""
        results_list.refresh()
        dialog.open()
        ui.run_javascript("""setTimeout(() => {
            const input = document.querySelector('.command-palette-input input');
            if (input) { input.focus(); input.select(); }
        }, 60)""")

    return open_palette
