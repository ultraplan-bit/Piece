"""
召回测试视图

职责:
- 渲染召回测试中栏（查询输入、过滤条件、三路召回明细）
- 渲染召回测试右栏（命中的 doc_title 列表与正文预览）

直接在进程内调用检索链路（resolve_database_keywords / get_docs），与检索 MCP
工具走同一份代码，只是不过 HTTP（同 logs_view 直读日志缓冲区的做法）。这样还能
拿到 debug_stats —— MCP 侧会把它剥掉只写进日志（retrieval/server.py），而三路
召回明细正是这个面板要展示的东西。
"""

from indexing.utils import run_sync
import inspect
import json
import time

from nicegui import ui

from app.i18n import t
from app.ui.components import chunk_markdown, collection_labels
from indexing.services.collection_service import list_collections
from retrieval.tools import get_docs, resolve_database_keywords

# 三路来源：debug_stats.fused_top_k 里的名次字段 -> 结果行上的短标签
_ROUTE_LABELS = {
    "exact_rank": "recall_test.route_exact",
    "bm25_rank": "recall_test.route_bm25",
    "vector_rank": "recall_test.route_vector",
}

# get-docs 单次最多取 3 篇，结果列表里把这几条标出来，
# 让用户知道 AI 实际大概率只会翻开最靠前的那几张卡片
_GET_DOCS_LIMIT = 3

# 三路全空或分词为空时，检索链路是以异常形式返回的，
# 这两种归到「没命中」而不是报错，否则最常见的情况看起来像崩了
_EMPTY_ERRORS = ("缺少检索结果", "未提取到有效关键词")


def _run_conditions(recall_state: dict) -> dict:
    """把当前输入归一成一次检索的条件快照（与 last_run["conditions"] 同构）。"""
    return {
        "query": (recall_state.get("query") or "").strip(),
        "filenames": _split_filenames(recall_state.get("filenames") or ""),
        "collections": sorted(recall_state.get("collection_names") or []),
        "include_descendants": bool(recall_state.get("include_descendants", True)),
    }


def is_stale(recall_state: dict) -> bool:
    """输入已被改动、当前结果仍来自上一次检索时为 True。"""
    last = (recall_state.get("last_run") or {}).get("conditions")
    if not last:
        return False
    return _run_conditions(recall_state) != last


def _conditions_changed(state: dict, refs: dict, **changes) -> None:
    state.update(changes)
    _refresh(refs, "recall_condition_status")


def _run_status_text(state: dict) -> str:
    if not state.get("is_running"):
        return ""
    elapsed = max(0, int(time.perf_counter() - state.get("started_at", time.perf_counter())))
    return t("recall_test.running_status", stage=t(state.get("stage", "recall_test.stage_search")), seconds=elapsed)


async def _maybe_await(result):
    """兼容同步/异步回调：返回协程时等待它。"""
    if inspect.isawaitable(result):
        await result


def _locate_handler(ui_refs: dict, item: dict, state: dict | None = None):
    """结果行的「在资料库中定位」：优先注入的精确回调，其次只打开文件。"""

    async def locate():
        doc = item.get("doc") or {}
        if state is not None:
            state.update(selected_result=str(item.get("chunk_id") or doc.get("chunk_id") or ""), restore_focus=True)
        callback = ui_refs.get("open_recall_result")
        if callback:
            await _maybe_await(callback(doc.get("file_id"), doc.get("chunk_id")))
            return
        fallback = ui_refs.get("open_task_file")
        if fallback and doc.get("file_id"):
            await _maybe_await(fallback(doc["file_id"]))
            return
        ui.notify(t("recall_test.locate_unavailable"), type="warning")

    return locate


def render_recall_test_middle(recall_state: dict, ui_refs: dict):
    """
    渲染召回测试中栏

    Args:
        recall_state: 召回测试状态（查询、过滤条件、结果、统计）
        ui_refs: UI 组件引用字典
    """
    ui_refs["recall_run_state"] = recall_state
    with ui.column().classes(
        "w-64 h-full flex flex-col overflow-hidden theme-panel gap-0"
    ).style("border-right: 1px solid var(--border-color)"):
        # 顶部标题栏
        with ui.row().classes(
            "w-full px-3 items-center justify-between"
        ).style("border-bottom: 1px solid var(--border-color); height: 44px"):
            ui.label(t("recall_test.title")).classes("text-sm font-medium theme-text")

        # 查询表单
        with ui.column().classes("w-full px-3 py-3 gap-3").style(
            "border-bottom: 1px solid var(--border-color)"
        ):
            query_input = ui.textarea(
                label=t("recall_test.query"),
                placeholder=t("recall_test.query_placeholder"),
                value=recall_state.get("query", ""),
                on_change=lambda e: _conditions_changed(recall_state, ui_refs, query=e.value),
            ).props("dense outlined autogrow input-class=text-sm").classes(
                "w-full theme-card theme-border-soft"
            )
            query_input.on("keydown", lambda: _run_search(recall_state, ui_refs), js_handler='''(event) => {
                if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !event.isComposing && !event.repeat) {
                    event.preventDefault(); emit(event);
                }
            }''')
            query_input.props('aria-keyshortcuts="Control+Enter Meta+Enter"')

            filter_count = int(bool((recall_state.get("filenames") or "").strip())) + int(bool(recall_state.get("collection_names")))
            filters_label = t("recall_test.filters_active_count", count=filter_count) if filter_count else t("recall_test.filters_toggle")
            filters_open = recall_state.get("filters_open", bool(filter_count))
            with ui.expansion(
                filters_label,
                icon="filter_list",
                value=filters_open,
                on_value_change=lambda e: recall_state.update(filters_open=bool(e.value)),
            ).props("dense").classes("w-full recall-filters-expansion"):
                with ui.column().classes("w-full pt-2 gap-2"):
                    ui.input(
                        label=t("recall_test.filenames"),
                        placeholder=t("recall_test.filenames_placeholder"),
                        value=recall_state.get("filenames", ""),
                        on_change=lambda e: _conditions_changed(recall_state, ui_refs, filenames=e.value),
                    ).props("dense outlined input-class=text-sm").classes(
                        "w-full theme-card theme-border-soft"
                    )

                    # 集合按名字传给检索链路（工具侧就是模糊匹配名字，不是 id）
                    ui.select(
                        [item["name"] for item in list_collections()],
                        value=list(recall_state.get("collection_names") or []),
                        multiple=True,
                        label=t("recall_test.collections"),
                        on_change=lambda e: _conditions_changed(recall_state, ui_refs, collection_names=e.value),
                    ).props("dense outlined options-dense use-chips").classes(
                        "w-full text-sm theme-card theme-border-soft"
                    )

                    ui.switch(t("collections.include_descendants"), value=recall_state.get("include_descendants", True),
                              on_change=lambda e: _conditions_changed(recall_state, ui_refs, include_descendants=e.value)).props("dense").classes("text-xs")

            @ui.refreshable
            def run_button():
                button = ui.button(
                    t("recall_test.run_again" if recall_state.get("has_run") else "recall_test.run"),
                    icon="search",
                    on_click=lambda: _run_search(recall_state, ui_refs),
                ).props("color=primary").classes("w-full")
                if recall_state.get("is_running"):
                    button.props("loading")

            ui_refs["recall_run_button"] = run_button
            run_button()
            ui.label(t("recall_test.run_shortcut")).classes("text-xs theme-text-muted")
            running = ui.label(_run_status_text(recall_state)).classes("text-xs theme-text-secondary").props('aria-live=off')
            ui_refs["recall_running_label"] = running
            ui.timer(1.0, lambda: running.set_text(_run_status_text(recall_state)))

            @ui.refreshable
            def recall_last_run():
                last = recall_state.get("last_run")
                if not last:
                    return
                conditions = last["conditions"]
                with ui.column().classes("w-full gap-0 pt-1"):
                    with ui.row().classes("w-full items-center gap-1"):
                        ui.icon("history", size="14px").classes("theme-text-muted")
                        ui.label(t("recall_test.last_run")).classes(
                            "text-xs font-medium theme-text-muted"
                        )
                    ui.label(conditions["query"]).classes(
                        "text-xs theme-text truncate"
                    ).tooltip(conditions["query"])
                    if conditions["filenames"]:
                        names = ", ".join(conditions["filenames"])
                        ui.label(f'{t("recall_test.filenames")}: {names}').classes(
                            "text-xs theme-text-muted truncate"
                        ).tooltip(names)
                    if conditions["collections"]:
                        suffix = (
                            f' ({t("collections.include_descendants")})'
                            if conditions["include_descendants"]
                            else ""
                        )
                        ui.label(
                            f'{t("recall_test.collections")}: '
                            + " · ".join(conditions["collections"])
                            + suffix
                        ).classes("text-xs theme-text-muted truncate")
                    ui.label(
                        t("recall_test.last_run_at", time=last["at"])
                    ).classes("text-xs theme-text-muted")

            ui_refs["recall_last_run"] = recall_last_run
            recall_last_run()

        # 检索明细（跑完才出现）
        with ui.scroll_area().classes("flex-1"):
            @ui.refreshable
            def recall_stats():
                stats = recall_state.get("stats")
                if not stats:
                    return
                with ui.expansion(t("recall_test.stats"), value=recall_state.get("stats_open", False),
                                  on_value_change=lambda event: recall_state.update(stats_open=event.value)).props(
                                      "dense").classes("w-full text-xs theme-text-muted"):
                    with ui.column().classes("w-full px-3 pb-3 gap-2"):
                        _stat_row(t("recall_test.route_exact"), str(stats["exact"]))
                        _stat_row(t("recall_test.route_bm25"), str(stats["bm25"]))
                        _stat_row(t("recall_test.route_vector"), str(stats["vector"]))
                        _stat_row(t("recall_test.fused"), str(stats["fused"]))
                        _stat_row(
                            t("recall_test.elapsed"), f"{stats['elapsed_ms']} ms"
                        )

                        file_ids = stats.get("file_ids_filter")
                        if file_ids:
                            _stat_row(t("recall_test.file_filter"), str(len(file_ids)))

                        tokens = stats.get("tokens") or []
                        if tokens:
                            ui.label(t("recall_test.tokens")).classes("text-xs theme-text-muted mt-1")
                            with ui.row().classes("w-full gap-1 flex-wrap"):
                                for token in tokens:
                                    ui.badge(token).props("dense outline").classes("text-xs")

            ui_refs["recall_stats"] = recall_stats
            recall_stats()


def render_recall_test_right(recall_state: dict, ui_refs: dict):
    """
    渲染召回测试右栏（召回结果列表）

    Args:
        recall_state: 召回测试状态
        ui_refs: UI 组件引用字典
    """
    with ui.column().classes("flex-1 h-full flex flex-col theme-content min-w-0 gap-0"):
        # 顶部信息区
        with ui.row().classes(
            "w-full px-5 items-center justify-between theme-sidebar"
        ).style("border-bottom: 1px solid var(--border-color); height: 44px"):
            with ui.row().classes("items-center gap-2"):
                ui.icon("manage_search", size="xs").classes("theme-text-accent")
                ui.label(t("recall_test.results")).classes(
                    "text-sm font-medium theme-text"
                )

            @ui.refreshable
            def recall_count():
                results = recall_state.get("results") or []
                if results:
                    ui.label(str(len(results))).classes("text-xs theme-text-muted")

            ui_refs["recall_count"] = recall_count
            recall_count()

        @ui.refreshable
        def condition_status():
            if is_stale(recall_state):
                _stale_banner(recall_state, ui_refs)

        ui_refs["recall_condition_status"] = condition_status
        condition_status()

        # 独立保存位置；输入变化只重画提示，不打断阅读。
        position = recall_state.get("results_scroll", 0)
        area = ui.scroll_area(on_scroll=lambda e: recall_state.update(results_scroll=e.vertical_position)).classes(
            "flex-1 min-w-0")
        ui_refs["recall_results_scroll"] = area
        with area:
            @ui.refreshable
            def recall_results():
                ui_refs["recall_result_elements"] = {}
                error = recall_state.get("error")
                results = recall_state.get("results") or []

                if error:
                    _placeholder("error_outline", t("recall_test.failed"), error)
                elif not recall_state.get("has_run"):
                    _placeholder(
                        "manage_search",
                        t("recall_test.empty"),
                        t("recall_test.empty_hint"),
                    )
                elif not results:
                    _placeholder(
                        "search_off",
                        t("recall_test.no_results"),
                        t("recall_test.no_results_hint"),
                    )
                else:
                    with ui.column().classes("w-full gap-1 px-4 py-3"):
                        ui.label(
                            t("recall_test.top_hint", limit=_GET_DOCS_LIMIT)
                        ).classes("text-xs theme-text-muted pb-1")
                        for index, item in enumerate(results, start=1):
                            _render_result(index, item, ui_refs, recall_state)

            ui_refs["recall_results"] = recall_results
            recall_results()
        ui.timer(0.05, lambda: area.scroll_to(pixels=position), once=True)
        if recall_state.pop("restore_focus", False):
            selected = json.dumps(str(recall_state.get("selected_result", "")))
            ui.timer(0.1, lambda: ui.run_javascript(
                f'''document.querySelector('[data-recall-result=' + CSS.escape({selected}) + '] .q-item')?.focus({{preventScroll:true}})'''), once=True)


def _stat_row(label: str, value: str):
    """一行「名称 —— 数值」的统计项"""
    with ui.row().classes("w-full items-center justify-between"):
        ui.label(label).classes("text-xs theme-text-muted")
        ui.label(value).classes("text-xs theme-text")


def _placeholder(icon: str, title: str, hint: str):
    """结果区的空状态/错误态占位"""
    with ui.column().classes(
        "w-full h-full items-center justify-center gap-1 px-8 py-16"
    ):
        ui.icon(icon, size="lg").classes("theme-text-muted")
        ui.label(title).classes("text-sm theme-text-muted")
        ui.label(hint).classes("text-xs theme-text-muted text-center")


def _stale_banner(recall_state: dict, ui_refs: dict | None = None):
    """旧结果与当前输入不一致时的提示：明确结果来自哪次条件。"""
    last = (recall_state.get("last_run") or {}).get("conditions") or {}
    query = last.get("query", "")
    with ui.row().classes(
        "w-full items-center gap-2 rounded-md px-3 py-2 theme-panel"
    ).style("border: 1px solid var(--border-color)"):
        ui.icon("warning_amber", size="16px").classes("theme-text-muted shrink-0")
        ui.label(t("recall_test.stale")).classes("text-xs theme-text flex-1 min-w-0")
        if query:
            ui.label(query).classes(
                "text-xs theme-text-muted truncate max-w-[12rem]"
            ).tooltip(f'{t("recall_test.last_run")}: {query}')
        if ui_refs is not None:
            ui.button(t("recall_test.run_again"), on_click=lambda: _run_search(recall_state, ui_refs)).props(
                "flat dense no-caps").set_enabled(not recall_state.get("is_running"))


def _render_result(index: int, item: dict, ui_refs: dict = None, state: dict | None = None):
    """
    渲染一条召回结果

    Args:
        index: 排名（从 1 开始）
        item: {"doc_title", "score", "routes", "doc"}
        ui_refs: UI 组件引用字典（提供「在资料库中定位」回调）
    """
    doc = item.get("doc") or {}
    state = state if state is not None else {}
    key = str(item.get("chunk_id") or doc.get("chunk_id") or index)
    expanded = state.setdefault("expanded_results", {})
    raw_views = state.setdefault("raw_results", {})

    def remember_expansion(event):
        expanded[key] = bool(event.value)
        if event.value:
            state["selected_result"] = key
            if ui_refs is not None:
                for item_key, element in ui_refs.get("recall_result_elements", {}).items():
                    if not element.is_deleted:
                        element.classes(add="recall-result-selected" if item_key == key else "",
                                        remove="recall-result-selected" if item_key != key else "")

    with ui.expansion(value=expanded.get(key, False), on_value_change=remember_expansion).props(
        f'dense dense-toggle expand-separator data-recall-result="{key}"').classes(
        "w-full rounded-md theme-card recall-result" + (" recall-result-selected" if state.get("selected_result") == key else "")
    ) as expansion:
        if ui_refs is not None:
            ui_refs.setdefault("recall_result_elements", {})[key] = expansion
        with expansion.add_slot("header"):
            with ui.row().classes("w-full items-center gap-2 min-w-0"):
                # 前 3 条高亮：AI 单次 get-docs 最多翻开这么多张
                rank_classes = "text-xs w-5 text-center shrink-0 "
                if index <= _GET_DOCS_LIMIT:
                    rank_classes += "theme-text-accent font-semibold"
                else:
                    rank_classes += "theme-text-muted"
                ui.label(str(index)).classes(rank_classes)

                ui.label(item["doc_title"]).classes(
                    "text-sm theme-text flex-1 min-w-0 truncate"
                )

                for route in item.get("routes") or []:
                    ui.badge(t(_ROUTE_LABELS[route])).props("dense outline").classes(
                        "text-xs shrink-0"
                    )

                ui.label(f"{item.get('score', 0):.3f}").classes(
                    "text-xs theme-text-muted shrink-0 w-10 text-right"
                )

        with ui.column().classes("w-full gap-1 px-3 pb-2 min-w-0"):
            if not doc:
                ui.label(t("recall_test.doc_missing")).classes(
                    "text-xs theme-text-muted"
                )
                return

            meta = [doc.get("filename", "")]
            if doc.get("heading_path"):
                meta.append(doc["heading_path"])
            meta.append(
                t(
                    "recall_test.chunk_position",
                    index=doc.get("chunk_index_in_file", 0),
                    total=doc.get("total_chunks_in_file", 0),
                )
            )
            with ui.row().classes("w-full items-center gap-2 min-w-0"):
                ui.label(" · ".join(part for part in meta if part)).classes(
                    "text-xs theme-text-muted flex-1 min-w-0 truncate"
                )
                if doc.get("file_id") and ui_refs is not None:
                    ui.button(
                        icon="my_location",
                        on_click=_locate_handler(ui_refs, item, state),
                    ).props(
                        f'flat dense round size=xs aria-label="{t("recall_test.locate")}"'
                    ).classes("theme-text-muted shrink-0").tooltip(
                        t("recall_test.locate")
                    )
                toggle_button = ui.button(icon="code").props(
                    f'flat dense round size=xs aria-label="{t("recall_test.toggle_view")}"'
                ).classes("theme-text-muted shrink-0").tooltip(
                    t("recall_test.toggle_view")
                )

            if doc.get("collections"):
                collection_labels(doc["collections"])

            # 默认按知识卡片的样子渲染 Markdown：表格、公式、图片在纯文本下没法看。
            # 但原文视图要留着 —— 排查召回问题时得能确认 AI 实际收到的那份纯文本，
            # 两份都渲染出来靠显隐切换，省得展开态被 refresh 冲掉
            chunk_text = doc.get("chunk_text", "")
            rendered = chunk_markdown(chunk_text, chunk_id=doc.get("chunk_id"), file_path=doc.get("file_path"))
            raw = ui.label(chunk_text).classes(
                "text-xs theme-text whitespace-pre-wrap"
            ).style("word-break: break-word")
            raw.set_visibility(bool(raw_views.get(key)))
            rendered.set_visibility(not raw_views.get(key))

            view = {"raw": bool(raw_views.get(key))}
            toggle_button.props(f"icon={'article' if view['raw'] else 'code'}")

            def toggle_view():
                view["raw"] = not view["raw"]
                raw_views[key] = view["raw"]
                rendered.set_visibility(not view["raw"])
                raw.set_visibility(view["raw"])
                toggle_button.props(f"icon={'article' if view['raw'] else 'code'}")

            toggle_button.on_click(toggle_view)


def _split_filenames(raw: str) -> list:
    """把「限定文件名」输入拆成列表（中英文逗号都认）"""
    return [part.strip() for part in raw.replace("，", ",").split(",") if part.strip()]


async def trigger_recall_search(recall_state: dict, ui_refs: dict, query: str):
    """外部入口（命令面板 / 资料库搜索）一键带入关键词并执行内容检索。"""
    text = (query or "").strip()
    if not text:
        return
    recall_state["query"] = text
    await _run_search(recall_state, ui_refs)


async def _run_search(recall_state: dict, ui_refs: dict):
    """跑一次召回：按返回的 chunk_id 取回正文，不按同名标题合并。"""
    query = (recall_state.get("query") or "").strip()
    if not query:
        ui.notify(t("recall_test.empty_query"), type="warning")
        return
    if recall_state.get("is_running"):
        return

    recall_state["is_running"] = True
    recall_state["running_query"] = query
    recall_state["started_at"] = time.perf_counter()
    recall_state["stage"] = "recall_test.stage_search"
    _refresh(ui_refs, "recall_run_button")
    _update_running(recall_state, ui_refs)

    conditions = _run_conditions(recall_state)
    try:
        filenames = conditions["filenames"]
        collections = conditions["collections"]

        started = time.perf_counter()
        result = await resolve_database_keywords(
            query,
            filenames=filenames or None,
            collections=collections or None,
            include_descendants=conditions["include_descendants"],
        )
        candidates = result.get("candidates", [])
        recall_state["stage"] = "recall_test.stage_read"
        _update_running(recall_state, ui_refs)
        # MCP 工具层限制每次 3 张；面板按精确 ID 批量预取全部 top-k。
        docs = (
            await run_sync(get_docs, chunk_ids=[item["chunk_id"] for item in candidates]) if candidates else {}
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        debug_stats = result.get("debug_stats", {})
        routes_by_id = {
            entry["chunk_id"]: [
                field for field in _ROUTE_LABELS if entry.get(field) is not None
            ]
            for entry in debug_stats.get("fused_top_k", [])
        }

        recall_state["results"] = [
            {
                "chunk_id": item["chunk_id"],
                "doc_title": item["doc_title"],
                "score": item["score"],
                "routes": routes_by_id.get(item["chunk_id"], []),
                "doc": docs.get(str(item["chunk_id"])),
            }
            for item in candidates
        ]
        recall_state["stats"] = {
            "exact": debug_stats.get("exact_recall_count", 0),
            "bm25": debug_stats.get("bm25_recall_count", 0),
            "vector": debug_stats.get("vector_recall_count", 0),
            "fused": result.get("stats", {}).get("total_fused_results", 0),
            "tokens": debug_stats.get("tokens") or [],
            "file_ids_filter": debug_stats.get("file_ids_filter"),
            "elapsed_ms": elapsed_ms,
        }
        recall_state["error"] = None
        recall_state.update(expanded_results={}, raw_results={}, selected_result=None, results_scroll=0)

    except Exception as e:
        message = str(e)
        recall_state["results"] = []
        recall_state["stats"] = None
        if message in _EMPTY_ERRORS:
            recall_state["error"] = None
        else:
            recall_state["error"] = message
            ui.notify(f"{t('recall_test.failed')}: {message}", type="negative")

    finally:
        recall_state["is_running"] = False
        _update_running(recall_state, ui_refs)
        recall_state["has_run"] = True
        # 记录本次运行的条件快照：输入改动后据此把旧结果标注为「非当前条件」
        recall_state["last_run"] = {
            "conditions": conditions,
            "at": time.strftime("%H:%M:%S"),
        }
        _refresh(
            ui_refs,
            "recall_run_button",
            "recall_last_run",
            "recall_stats",
            "recall_count",
            "recall_results",
            "recall_condition_status",
        )
        area = ui_refs.get("recall_results_scroll")
        if area is not None and not area.is_deleted:
            area.scroll_to(pixels=0)


def _update_running(state: dict, refs: dict) -> None:
    label = refs.get("recall_running_label")
    if label is not None and not label.is_deleted:
        label.set_text(_run_status_text(state))
    callback = refs.get("refresh_upload_activity")
    if callback:
        callback()


def _refresh(ui_refs: dict, *keys: str):
    """刷新指定的可刷新组件（未渲染时跳过）"""
    for key in keys:
        component = ui_refs.get(key)
        if component and any(not target.container.is_deleted for target in getattr(component, "targets", [])):
            component.refresh()
