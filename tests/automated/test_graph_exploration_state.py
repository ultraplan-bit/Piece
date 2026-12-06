"""探索现场、分页与后台刷新之间的行为回归。"""
import asyncio
from copy import deepcopy
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from indexing.services import knowledge_service as service
from app.ui.views.graph_view import GraphWorkbench


def write(**parts):
    for index, relation in enumerate(parts.get("relations", [])):
        relation.setdefault("ref", f"r{index}")
    return service.apply({"request_key": uuid4().hex, "reason": "探索回归", **parts})


def test_selection_history_and_source_return_do_not_recenter(knowledge_base):
    result = write(objects=[{"ref": key, "kind": "concept", "title": key} for key in ("A", "B", "C")],
                   relations=[{"source": {"ref": "A"}, "target": {"ref": key}, "predicate": "related_to",
                               "description": key, "basis": "explicit"} for key in ("B", "C")])
    a, b = (result["refs"][key]["id"] for key in ("A", "B"))
    view = GraphWorkbench()

    async def scenario():
        await view.select("object", a)
        await view.set_mode("graph")
        view.positions[a] = (52, 31)
        view.viewport = {"zoom": 1.7, "center": [40, 60]}
        original = deepcopy(view.graph)
        await view.select("object", b)
        assert view.mode == "graph" and view.inspector_open
        assert view.graph == original and view.graph["root_id"] == a
        assert view.viewport["zoom"] == 1.7
        await view.back_exploration()
        assert view.selected_object == a and view.positions[a] == (52, 31)
        assert view.viewport == {"zoom": 1.7, "center": [40, 60]}
        await view.select("object", b)
        await view.view_graph()
        assert view.graph["root_id"] == b
        await view.back_exploration()
        assert view.graph["root_id"] == a and view.selected_object == b
    asyncio.run(scenario())


def test_catalog_selection_switches_local_neighborhood_and_restores_history(knowledge_base):
    result = write(objects=[{"ref": key, "kind": "concept", "title": key}
                            for key in ("A", "AX", "B", "BY", "BZ", "hidden", "isolated")],
                   relations=[{"source": {"ref": source}, "target": {"ref": target}, "predicate": predicate,
                               "description": "目录切换回归", "basis": "explicit"}
                              for source, target, predicate in (("A", "AX", "part_of"), ("B", "BY", "part_of"),
                                                                ("BY", "BZ", "part_of"), ("B", "hidden", "supports"))])
    ids = {key: record["id"] for key, record in result["refs"].items()}
    view = GraphWorkbench()
    view.depth, view.predicates, view.relation_statuses = 2, ["part_of"], ["active"]

    async def scenario():
        await view.select("object", ids["A"])
        await view.set_mode("graph")
        view.positions, view.viewport = {ids["A"]: (52, 31)}, {"zoom": 1.7, "center": [40, 60]}
        original = deepcopy(view.graph)
        await view.select("object", ids["B"], center=True)
        assert view.graph["root_id"] == view.selected_object == view.detail["record"]["id"] == ids["B"]
        assert {node["id"] for node in view.graph["nodes"]} == {ids[key] for key in ("B", "BY", "BZ")}
        assert {(edge["source_id"], edge["target_id"]) for edge in view.graph["edges"]} == {
            (ids["B"], ids["BY"]), (ids["BY"], ids["BZ"])}
        assert view.positions == {} and view.viewport == {}
        assert view.depth == 2 and view.predicates == ["part_of"] and view.relation_statuses == ["active"]
        assert len(view._graph_queries) == 1 and view._graph_queries[0]["root_id"] == ids["B"]
        await view.poll_graph(lambda: True)
        assert view.graph["root_id"] == ids["B"]

        # Re-selecting the current center must not discard the user's view.
        view.positions, view.viewport = {ids["B"]: (12, 24)}, {"zoom": 2.2}
        await view.select("object", ids["B"], center=True)
        assert view.positions == {ids["B"]: (12, 24)} and view.viewport == {"zoom": 2.2}
        await view.back_exploration()
        assert view.graph == original and view.selected_object == ids["A"]
        assert view.positions == {ids["A"]: (52, 31)}
        assert view.viewport == {"zoom": 1.7, "center": [40, 60]}

        await view.select("object", ids["isolated"], center=True)
        assert view.graph["root_id"] == ids["isolated"]
        assert [node["id"] for node in view.graph["nodes"]] == [ids["isolated"]]
        assert view.graph["edges"] == []

    asyncio.run(scenario())


def test_catalog_selection_preserves_global_scope(knowledge_base):
    result = write(objects=[{"ref": key, "kind": "concept", "title": key} for key in ("A", "B")],
                   relations=[{"source": {"ref": "A"}, "target": {"ref": "B"}, "predicate": "is_a",
                               "description": "分类关系", "basis": "explicit"}])
    target = result["refs"]["B"]["id"]
    view = GraphWorkbench()

    async def scenario():
        await view.show_global_graph()
        original = deepcopy(view.graph)
        view.viewport = {"zoom": 1.8, "center": [30, 40]}
        await view.select("object", target, center=True)
        assert view.detail["record"]["id"] == target and view.selected_object == target
        assert view.graph == original and view.overview and view.layout == "auto"
        assert view.viewport == {"zoom": 1.8, "center": [30, 40]}

    asyncio.run(scenario())


def test_catalog_hierarchy_selection_preserves_relation_scope_and_history(knowledge_base):
    pairs = (("A", "AX", "is_a"), ("B", "BY", "is_a"),
             ("C", "B", "depends_on"), ("B", "D", "depends_on"), ("E", "C", "depends_on"))
    result = write(objects=[{"ref": key, "kind": "concept", "title": key}
                            for key in ("A", "AX", "B", "BY", "C", "D", "E", "isolated")],
                   relations=[{"source": {"ref": source}, "target": {"ref": target}, "predicate": predicate,
                               "description": "层级目录切换", "basis": "explicit"}
                              for source, target, predicate in pairs])
    ids = {key: record["id"] for key, record in result["refs"].items()}
    view = GraphWorkbench()
    view.relation_statuses = ["active"]

    async def scenario():
        await view.show_global_graph()
        await view.show_hierarchy()
        # The overview's root is just its first record; choosing it must still focus the hierarchy.
        first = view.graph["root_id"]
        await view.select("object", first, center=True)
        assert not view.overview and view.graph["root_id"] == first
        await view.select("object", ids["A"], center=True)
        assert view.layout == "hierarchy" and view.predicates == ["is_a"]
        assert {node["id"] for node in view.graph["nodes"]} == {ids["A"], ids["AX"]}
        view.positions, view.viewport = {ids["A"]: (52, 31)}, {"zoom": 1.7, "center": [40, 60]}
        original = deepcopy(view.graph)
        await view.select("object", ids["B"], center=True)
        assert view.graph["root_id"] == view.detail["record"]["id"] == ids["B"]
        assert {node["id"] for node in view.graph["nodes"]} == {ids["B"], ids["BY"]}
        assert view.predicates == ["is_a"] and view.relation_statuses == ["active"]
        await view.back_exploration()
        assert view.graph == original and view.selected_object == ids["A"]
        assert view.viewport == {"zoom": 1.7, "center": [40, 60]}
        assert view.positions == {ids["A"]: (52, 31)}

        await view.select("object", ids["B"], center=True)
        await view.select("object", ids["BY"], reveal=True)
        assert view.graph["root_id"] == ids["B"]
        view.positions, view.viewport = {ids["B"]: (900, 900)}, {"zoom": 2.5}
        await view.reload_on_change("predicates", ["depends_on"])
        assert view.layout == "hierarchy" and not view.overview
        assert view.graph["root_id"] == ids["B"] and view.selected_object == ids["BY"]
        assert view.positions == {} and view.viewport == {}
        assert {node["id"] for node in view.graph["nodes"]} == {ids[key] for key in ("B", "C", "D")}
        rendered = {node["id"]: node for node in view.graph_chart_options()["series"][0]["data"]}
        assert rendered[ids["C"]]["y"] > rendered[ids["B"]]["y"] > rendered[ids["D"]]["y"]
        await view.select("object", ids["C"], reveal=True)
        view.positions, view.viewport = {ids["B"]: (900, 900)}, {"zoom": 2.5}
        await view.reload_on_change("depth", 2)
        assert view.graph["root_id"] == ids["B"] and view.selected_object == ids["C"]
        assert view.positions == {} and view.viewport == {}
        rendered = {node["id"]: node for node in view.graph_chart_options()["series"][0]["data"]}
        assert set(rendered) == {ids[key] for key in ("B", "C", "D", "E")}
        assert rendered[ids["E"]]["y"] > rendered[ids["C"]]["y"] > rendered[ids["B"]]["y"]
        # Explicit expansion leaves hierarchy mode and centers the inspected node.
        await view.expand_selected()
        assert view.layout == "auto" and not view.overview and view.graph["root_id"] == ids["C"]
        assert view.predicates is None and view.relation_statuses == ["active"]
        await view.back_exploration()
        assert view.layout == "hierarchy" and view.graph["root_id"] == ids["B"] and view.depth == 2
        await view.poll_graph(lambda: True)
        assert view.graph["root_id"] == ids["B"]
        assert all(query["predicates"] == ["depends_on"] for query in view._graph_queries)

        await view.select("object", ids["isolated"], center=True)
        rendered = view.graph_chart_options()["series"][0]
        assert [node["id"] for node in rendered["data"]] == [ids["isolated"]]
        assert rendered["links"] == []
        await view.show_global_graph()
        assert view.overview and view.layout == "auto" and view.predicates is None
        assert view.relation_statuses == ["active"] and view._hierarchy_return_state is None
        assert len(view.graph["edges"]) == len(pairs)

    asyncio.run(scenario())


@pytest.mark.parametrize("layout", ["auto", "hierarchy"])
def test_old_catalog_graph_response_cannot_replace_newer_selection(knowledge_base, monkeypatch, layout):
    result = write(objects=[{"ref": key, "kind": "concept", "title": key} for key in ("A", "B", "C")])
    ids = {key: result["refs"][key]["id"] for key in ("A", "B", "C")}
    view = GraphWorkbench()

    async def scenario():
        await view.select("object", ids["A"])
        await view.set_mode("graph")
        if layout == "hierarchy":
            await view.show_hierarchy()
            await view.select("object", ids["A"], center=True)
        old_ready, old_release = asyncio.Event(), asyncio.Event()
        new_ready, new_release = asyncio.Event(), asyncio.Event()
        read, scoped = view.read_graph, view._scoped_call

        async def delayed_graph(function, **params):
            response = await read(function, **params)
            if params.get("root_id") == ids["B"]:
                old_ready.set()
                await old_release.wait()
            return response

        async def delayed_record(function, **params):
            if function is service.get_record and params.get("id") == ids["C"]:
                new_ready.set()
                await new_release.wait()
            return await scoped(function, **params)

        monkeypatch.setattr(view, "read_graph", delayed_graph)
        monkeypatch.setattr(view, "_scoped_call", delayed_record)
        older = asyncio.create_task(view.select("object", ids["B"], center=True))
        await asyncio.wait_for(old_ready.wait(), timeout=5)
        newer = asyncio.create_task(view.select("object", ids["C"], center=True))
        await asyncio.wait_for(new_ready.wait(), timeout=5)
        old_release.set()
        await older
        # The newer click has begun, but has not yet requested its graph.
        assert view.graph["root_id"] == ids["A"]
        new_release.set()
        await newer
        assert view.graph["root_id"] == view.selected_object == view.detail["record"]["id"] == ids["C"]
        assert [query["root_id"] for query in view._graph_queries] == [ids["C"]]

    asyncio.run(scenario())


def test_more_than_one_hundred_neighbors_survive_poll_and_collapse(knowledge_base):
    root = write(objects=[{"ref": "root", "kind": "concept", "title": "中心"}])["refs"]["root"]["id"]
    for offset in range(0, 120, 20):
        write(objects=[{"ref": str(i), "kind": "entity", "title": f"节点{i}"} for i in range(offset, offset + 20)],
              relations=[{"source": {"id": root}, "target": {"ref": str(i)}, "predicate": "depends_on",
                          "description": "邻居", "basis": "explicit"} for i in range(offset, offset + 20)])
    view = GraphWorkbench()

    async def scenario():
        await view.select("object", root)
        await view.set_mode("graph")
        assert len(view.graph["nodes"]) == 100
        offset = view.graph["next_neighbor_offset"]
        other = next(node["id"] for node in view.graph["nodes"] if node["id"] != root)
        await view.select("object", other)
        await view.load_graph(expand=True, neighbor_offset=offset, expand_root=root)
        assert len(view.graph["nodes"]) == 121
        assert len(view.graph["edges"]) == 120
        await view.poll_graph(lambda: True)
        assert len(view.graph["nodes"]) == 121
        assert len(view.graph["edges"]) == 120
        view.selected_object = root
        await view.collapse_selected()
        assert len(view.graph["nodes"]) == 100
        assert view.graph["next_neighbor_offset"] is not None
    asyncio.run(scenario())


def test_overview_node_and_edge_pagination_survives_poll(knowledge_base, monkeypatch):
    result = write(objects=[{"ref": str(i), "kind": "concept", "title": str(i)} for i in range(6)],
                   relations=[{"source": {"ref": str(i)}, "target": {"ref": str(j)}, "predicate": "related_to",
                               "description": "连接", "basis": "explicit"} for i in range(6) for j in range(i + 1, 6)])
    original = service.graph_overview

    def small_pages(**kwargs):
        return original(**{**kwargs, "max_nodes": 2, "max_edges": 2})

    monkeypatch.setattr(service, "graph_overview", small_pages)
    view = GraphWorkbench()
    view.mode = "graph"

    async def scenario():
        await view.show_global_graph()
        while view.graph["next_offset"] is not None:
            await view.load_overview(more=True)
        while view.graph["next_edge_offset"] is not None:
            await view.load_overview(more_edges=True)
        assert len(view.graph["nodes"]) == 6 and len(view.graph["edges"]) == 15
        assert view.graph["next_offset"] is None and not view.graph["truncated"]
        await view.poll_graph(lambda: True)
        assert len(view.graph["nodes"]) == 6 and len(view.graph["edges"]) == 15
        assert view.graph["next_offset"] is None and not view.graph["truncated"]
        # 关系排序变化不能让后台分页产生缺少端点的关系。
        object_id = result["refs"]["0"]["id"]
        preview = service.delete({"kind": "object", "id": object_id, "expected_revision": 1})
        service.delete({"kind": "object", "id": object_id, "expected_revision": 1,
                        "request_key": uuid4().hex, "impact_token": preview["impact_token"],
                        "dry_run": False, "confirmed": True})
        await view.poll_graph(lambda: True)
        ids = {node["id"] for node in view.graph["nodes"]}
        assert object_id not in ids
        assert all(edge["source_id"] in ids and edge["target_id"] in ids for edge in view.graph["edges"])
        view.graph_chart_options()
    asyncio.run(scenario())


def test_late_position_read_cannot_reverse_two_node_clicks(monkeypatch):
    """第一次点击保存视角较慢时，第二次点击仍然拥有最终选择权。"""
    view = GraphWorkbench()
    view.mode = "graph"

    async def scenario():
        gates = [asyncio.Event(), asyncio.Event()]
        entered = []

        async def positions():
            index = len(entered)
            entered.append(index)
            if index < 2:
                await gates[index].wait()

        async def scoped_call(function, **params):
            if "kind" in params:
                return {"kind": params["kind"], "record": {"id": params["id"]}}
            return {"root_id": params.get("root_id"), "nodes": [], "edges": []}

        monkeypatch.setattr(view, "remember_positions", positions)
        monkeypatch.setattr(view, "_scoped_call", scoped_call)
        monkeypatch.setattr(view, "highlight_selection", lambda: None)
        monkeypatch.setattr(view, "update_chart", lambda: None)
        monkeypatch.setattr(view, "show_inspector", lambda: None)
        first = asyncio.create_task(view.select("object", "earlier"))
        await asyncio.sleep(0)
        latest = asyncio.create_task(view.select("object", "latest"))
        await asyncio.sleep(0)
        gates[1].set()
        await latest
        assert view.selected_object == "latest"
        gates[0].set()
        await first
        assert view.selected_object == "latest"
        assert view.detail["record"]["id"] == "latest"
        assert len(view.exploration_history) == 1

    asyncio.run(scenario())


def test_late_filter_cannot_replace_newer_filter(monkeypatch):
    view = GraphWorkbench()
    view.overview = True
    loads = []

    async def scenario():
        gates = [asyncio.Event(), asyncio.Event()]
        entered = []

        async def positions():
            index = len(entered)
            entered.append(index)
            await gates[index].wait()

        async def load(**kwargs):
            loads.append(view.predicates)

        monkeypatch.setattr(view, "remember_positions", positions)
        monkeypatch.setattr(view, "load_overview", load)
        first = asyncio.create_task(view.reload_on_change("predicates", ["supports"]))
        await asyncio.sleep(0)
        latest = asyncio.create_task(view.reload_on_change("predicates", ["contradicts"]))
        await asyncio.sleep(0)
        gates[1].set()
        await latest
        gates[0].set()
        await first
        assert view.predicates == ["contradicts"]
        assert loads == [["contradicts"]]

    asyncio.run(scenario())


def test_old_graph_action_does_not_change_new_graph_layout(monkeypatch):
    view = GraphWorkbench()
    view.graph_id = "old"

    async def scenario():
        release = asyncio.Event()
        monkeypatch.setattr(view, "remember_positions", release.wait)
        monkeypatch.setattr(view, "search", AsyncMock())
        monkeypatch.setattr(view, "load_overview", AsyncMock())
        old_action = asyncio.create_task(view.change_layout("hierarchy"))
        await asyncio.sleep(0)
        await view.select_graph("new")
        release.set()
        await old_action
        assert view.graph_id == "new"
        assert view.layout == "auto"
        assert view.exploration_history == []

    asyncio.run(scenario())


def test_old_chart_position_response_does_not_overwrite_replacement_chart(monkeypatch):
    from nicegui import ui

    view = GraphWorkbench()
    view.graph_id = "old"
    view.chart = SimpleNamespace(id=1, is_deleted=False)

    async def scenario():
        release = asyncio.Event()

        async def javascript(*args, **kwargs):
            await release.wait()
            return {"points": {"old": [99, 99]}, "center": [12, 13], "zoom": 4}

        monkeypatch.setattr(ui, "run_javascript", javascript)
        pending = asyncio.create_task(view.remember_positions())
        await asyncio.sleep(0)
        view.chart = SimpleNamespace(id=2, is_deleted=False)
        view.graph_id = "new"
        view.positions = {"new": (1, 2)}
        view.viewport = {"zoom": 1}
        release.set()
        await pending
        assert view.positions == {"new": (1, 2)}
        assert view.viewport == {"zoom": 1}

    asyncio.run(scenario())


def test_hierarchy_predicate_change_relayouts_after_position_readback(monkeypatch):
    view = GraphWorkbench()
    view.mode, view.layout, view.overview = "graph", "hierarchy", True
    view.predicates = ["is_a"]
    view.graph = {"root_id": "a", "nodes": [], "edges": [], "overview": True,
                  "total_nodes": 0, "total_edges": 0, "truncated": False}

    async def scenario():
        async def remember():
            view.positions = {"a": (90, 600)}
            view.viewport = {"zoom": 3, "center": [90, 600]}

        async def call(*args, **kwargs):
            return deepcopy(view.graph)

        monkeypatch.setattr(view, "remember_positions", remember)
        monkeypatch.setattr(view, "_scoped_call", call)
        await view.reload_on_change("predicates", ["part_of"])
        assert view.positions == {} and view.viewport == {}
        await view.load_overview()
        assert view.positions == {"a": (90, 600)} and view.viewport["zoom"] == 3

    asyncio.run(scenario())


def test_clear_hierarchy_filters_resets_layout_after_readback_but_global_keeps_view(monkeypatch):
    view = GraphWorkbench()
    view.mode, view.layout, view.overview = "graph", "hierarchy", True
    view.predicates = ["part_of"]
    view.graph = {"root_id": "a", "nodes": [], "edges": [], "overview": True,
                  "total_nodes": 0, "total_edges": 0, "truncated": False}

    async def scenario():
        async def remember():
            view.positions = {"a": (90, 600)}
            view.viewport = {"zoom": 3, "center": [90, 600]}

        async def call(*args, **kwargs):
            return deepcopy(view.graph)

        monkeypatch.setattr(view, "remember_positions", remember)
        monkeypatch.setattr(view, "_scoped_call", call)
        await view.clear_graph_filters()
        assert view.layout == "auto" and view.predicates is None
        assert view.positions == {} and view.viewport == {}
        view.predicates = ["supports"]
        await view.clear_graph_filters()
        assert view.positions == {"a": (90, 600)}
        assert view.viewport == {"zoom": 3, "center": [90, 600]}

    asyncio.run(scenario())


def test_leaving_hierarchy_restores_previous_overview_filters(knowledge_base):
    write(objects=[{"ref": key, "kind": "concept", "title": key} for key in ("A", "B", "C")],
          relations=[
              {"source": {"ref": "A"}, "target": {"ref": "B"}, "predicate": "is_a",
               "description": "分类关系", "basis": "explicit"},
              {"source": {"ref": "A"}, "target": {"ref": "C"}, "predicate": "related_to",
               "description": "一般关系", "basis": "explicit"},
          ])
    view = GraphWorkbench()
    view.mode = "graph"

    async def scenario():
        await view.show_global_graph()
        assert view.predicates is None and len(view.graph["edges"]) == 2
        await view.show_hierarchy()
        assert view.layout == "hierarchy" and view.predicates == ["is_a"]
        await view.show_global_graph()
        assert view.layout == "auto" and view.predicates is None
        assert len(view.graph["edges"]) == 2
        assert view._hierarchy_return_state is None

    asyncio.run(scenario())


def test_old_layout_position_response_does_not_overwrite_new_layout(monkeypatch):
    from nicegui import ui

    view = GraphWorkbench()
    view.layout = "hierarchy"
    view.chart = SimpleNamespace(id=1, is_deleted=False)

    async def scenario():
        release = asyncio.Event()

        async def javascript(*args, **kwargs):
            await release.wait()
            return {"points": {"a": [99, 99]}, "center": [12, 13], "zoom": 4}

        monkeypatch.setattr(ui, "run_javascript", javascript)
        pending = asyncio.create_task(view.remember_positions())
        await asyncio.sleep(0)
        view.layout = "auto"
        view.positions, view.viewport = {"a": (1, 2)}, {"zoom": 1}
        release.set()
        await pending
        assert view.positions == {"a": (1, 2)} and view.viewport == {"zoom": 1}

    asyncio.run(scenario())
