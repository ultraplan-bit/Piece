"""工作台全局导航；左侧常驻内容工作区与接入入口，顶栏只留位置与低频诊断。"""
from functools import partial
from types import SimpleNamespace
from typing import Callable

from nicegui import ui

from app.i18n import t
from app.skills import get_version
from app.ui.views.task_activity import render_task_activity
from indexing.mcp.config import SERVICE_NAMES
from indexing.services.config_service import mcp_service_status


PRIMARY_NAV_ITEMS = (
    ("files", "library_books"),
    ("wiki", "article"),
    ("graph", "hub"),
)

INTEGRATION_NAV_ITEMS = (
    ("mcp_config", "settings_input_component"),
    ("skills", "extension"),
    ("zotero", "local_library"),
)

DIAGNOSTIC_MENU_ITEMS = (
    ("recall_test", "manage_search"),
    ("logs", "description"),
)


def summarize_mcp_status() -> dict[str, str]:
    """汇总本机 MCP 服务的实时监听状态；只反映本机端口状态，不表示客户端已连接。"""
    statuses = [mcp_service_status(service) for service in SERVICE_NAMES]
    known = [item["status"] for item in statuses if item is not None]
    if not known:
        return {"state": "unavailable", "label": t("sidebar.mcp_status_unavailable"), "badge": ""}
    failed = sum(1 for item in known if item == "failed")
    if failed:
        return {"state": "failed", "label": t("sidebar.mcp_status_failed", count=failed), "badge": str(failed)}
    if any(item in ("starting", "stopping") for item in known):
        return {"state": "pending", "label": t("sidebar.mcp_status_pending"), "badge": ""}
    ready = sum(1 for item in known if item == "ready")
    enabled = sum(1 for item in known if item != "disabled")
    if ready:
        return {"state": "ready", "label": t("sidebar.mcp_status_ready", ready=ready, total=enabled), "badge": f"{ready}/{enabled}"}
    return {"state": "disabled", "label": t("sidebar.mcp_status_disabled"), "badge": ""}


def render_app_header(current_view: dict, switch_view: Callable, callbacks: dict | None = None,
                      *, state: dict | None = None, file_handlers=None):
    with ui.row().classes("app-header w-full items-center flex-nowrap gap-2") as header:
        ui.button(icon="menu", color=None, on_click=(callbacks or {}).get("toggle_navigation")).props(
            f'flat dense round size=sm aria-label="{t("workspace.navigation")}"'
        ).classes("theme-text-muted").tooltip(t("workspace.navigation"))
        ui.label(t("app.name")).classes("app-brand font-semibold theme-text").tooltip(f"Piece v{get_version()}")
        ui.icon("chevron_right", size="xs").classes("theme-text-muted")
        title = ui.label().classes("app-view-title text-sm theme-text-secondary")
        ui.space()
        if state is not None:
            render_task_activity(state, callbacks or {}, file_handlers)
        with ui.button(t("sidebar.tools_diagnostics"), icon="build", color=None).props("flat dense no-caps").classes("app-tools theme-text-secondary"):
            with ui.menu().props("auto-close"):
                for key, icon in DIAGNOSTIC_MENU_ITEMS:
                    with ui.menu_item(on_click=partial(switch_view, key)).props(
                        f'role=menuitem aria-label="{t(f"sidebar.{key}")}"'
                    ).classes("gap-3"):
                        ui.icon(icon, size="xs").classes("theme-text-muted").props("aria-hidden=true")
                        ui.label(t(f"sidebar.{key}"))
        for key, icon in (("cloud_sync", "cloud_sync"), ("settings", "settings")):
            button = ui.button(icon=icon, color=None, on_click=partial(switch_view, key)).props(
                f'flat dense round size=sm aria-label="{t(f"sidebar.{key}")}"'
            ).classes("theme-text-muted").tooltip(t(f"sidebar.{key}"))
            if key == "settings":
                button.props('data-open-settings aria-keyshortcuts="Control+, Meta+,"')

    def refresh():
        if header.is_deleted:
            return
        title.set_text(t(f"sidebar.{current_view['value']}"))

    refresh()
    return SimpleNamespace(refresh=refresh)


def _render_nav_buttons(nav_items: tuple[tuple[str, str], ...], switch_view: Callable | None, items: dict):
    mcp_status_widgets = None
    for key, icon in nav_items:
        with ui.button(color=None, on_click=partial(switch_view, key) if switch_view else None).props(
            "flat dense no-caps no-ripple align=left"
        ).classes("workspace-nav-item w-full") as nav:
            ui.icon(icon, size="18px").props("aria-hidden=true")
            label = ui.label(t(f"sidebar.{key}")).classes("navigation-label")
            if key == "mcp_config":
                with ui.row().classes("sidebar-mcp-badge items-center gap-1 flex-nowrap").props("aria-hidden=true"):
                    mcp_dot = ui.element("span").classes("sidebar-mcp-dot")
                    mcp_badge_text = ui.label().classes("sidebar-mcp-badge-text text-xs")
                tooltip = ui.tooltip()
                mcp_status_widgets = (mcp_dot, mcp_badge_text, tooltip)
            else:
                ui.tooltip().bind_text_from(label, "text")
            items[key] = (nav, label)
    return mcp_status_widgets


def render_sidebar(current_view: dict, ui_refs: dict, state: dict, file_handlers, switch_view: Callable | None = None):
    items = {}
    with ui.column().classes("workspace-sidebar w-full h-full theme-sidebar gap-0 overflow-hidden") as sidebar:
        ui_refs["sidebar_container"] = sidebar
        with ui.column().classes("workspace-primary w-full gap-1"):
            _render_nav_buttons(PRIMARY_NAV_ITEMS, switch_view, items)
        ui.space()
        ui.element("div").classes("workspace-nav-divider").props("aria-hidden=true")
        with ui.column().classes("workspace-integrations w-full gap-1"):
            ui.label(t("sidebar.tools_integrations")).classes("workspace-nav-heading")
            mcp_status_widgets = _render_nav_buttons(INTEGRATION_NAV_ITEMS, switch_view, items)
        with ui.column().classes("sidebar-footer w-full"):
            with ui.row().classes("w-full items-center gap-1 library-footer flex-nowrap"):
                ui.icon("storage", size="xs").classes("theme-text-muted shrink-0").props("aria-hidden=true")
                ui_refs["stats_label"] = ui.label(state.get("stats_text", t("stats.loading"))).classes("navigation-label text-xs theme-text-muted")
                ui.tooltip().bind_text_from(ui_refs["stats_label"], "text")

    def refresh():
        # 切换工作区只更新状态，不销毁导航按钮，快速连续点击不会丢失。
        if sidebar.is_deleted:
            return
        sidebar.classes(add="navigation-collapsed" if state.get("navigation_collapsed") else "",
                        remove="navigation-collapsed" if not state.get("navigation_collapsed") else "")
        for key, (nav, label) in items.items():
            selected = current_view["value"] == key
            label.set_text(t(f"sidebar.{key}"))
            nav._props["aria-label"] = t(f"sidebar.{key}")
            if key == "files":
                nav._props["data-import-collection"] = "all"
                nav._props["data-import-label"] = t("files.drop_library")
            nav.classes(remove="workspace-nav-active theme-text-secondary",
                        add="workspace-nav-active" if selected else "theme-text-secondary")
            nav.props("aria-current=page" if selected else "", remove="aria-current" if not selected else None)
            nav.update()
        if mcp_status_widgets is not None:
            mcp_dot, mcp_badge_text, mcp_tooltip = mcp_status_widgets
            summary = summarize_mcp_status()
            mcp_dot.props(f'data-state={summary["state"]}')
            mcp_badge_text.set_text(summary["badge"])
            mcp_badge_text.set_visibility(bool(summary["badge"]))
            mcp_badge_text.classes(
                remove="theme-danger theme-text-muted",
                add="theme-danger" if summary["state"] == "failed" else "theme-text-muted",
            )
            mcp_tooltip.set_text(t("sidebar.mcp_status_hint", status=summary["label"]))
            items["mcp_config"][0].props(f'data-mcp-state={summary["state"]}')

    refresh()
    return SimpleNamespace(refresh=refresh)
