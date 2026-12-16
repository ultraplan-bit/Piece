"""Stable Wiki evidence resolution after chunk changes and reindexing."""

from uuid import uuid4

from indexing.database import get_db_cursor
from indexing.services import wiki_service
from indexing.services.knowledge_common import evidence_states


def _seed_file(title, chunks):
    with get_db_cursor(write=True) as cursor:
        cursor.execute("INSERT INTO files(file_hash,filename,file_path) VALUES (?,?,?)",
                       (uuid4().hex, f"{title}.md", f"/{title}.md"))
        file_id = cursor.lastrowid
        ids = []
        for index, (body, heading) in enumerate(chunks):
            cursor.execute("INSERT INTO chunks(file_id,doc_title,chunk_text,chunk_index,heading_path) "
                           "VALUES (?,?,?,?,?)", (file_id, title, body, index, heading))
            ids.append(cursor.lastrowid)
    return file_id, ids


def _add_evidence(file_id, chunk_id, quote):
    result = wiki_service.apply({
        "request_key": uuid4().hex,
        "reason": "测试来源定位",
        "pages": [{"ref": "page", "kind": "topic", "title": "来源定位测试"}],
        "evidence": [{
            "page": {"ref": "page"},
            "source_kind": "piece",
            "source_library_id": wiki_service.library_id(),
            "source_file_id": file_id,
            "source_chunk_id": chunk_id,
            "quote": quote,
        }],
    })
    assert result["committed"] and not result["partial"], result
    return result["evidence"][0]["id"]


def _replace_chunks(file_id, chunks):
    with get_db_cursor(write=True) as cursor:
        cursor.execute("DELETE FROM chunks WHERE file_id=?", (file_id,))
        ids = []
        for index, (body, heading) in enumerate(chunks):
            cursor.execute("INSERT INTO chunks(file_id,doc_title,chunk_text,chunk_index,heading_path) "
                           "VALUES (?,?,?,?,?)", (file_id, "资料", body, index, heading))
            ids.append(cursor.lastrowid)
    return ids


def _evidence(evidence_id):
    return wiki_service.get_record(kind="evidence", id=evidence_id)["record"]


def test_reindex_reanchors_unique_exact_quote_with_saved_page_context(knowledge_base):
    file_id, [old_chunk] = _seed_file("资料", [("来源里有一段稳定引文。", "资料 / 第3页 / 正文")])
    evidence_id = _add_evidence(file_id, old_chunk, "稳定引文。")
    new_page_chunk, other_page_chunk = _replace_chunks(file_id, [
        ("重新切分后仍有稳定引文。", "资料 / 第3页 / 新分段"),
        ("重复主题中的稳定引文。", "资料 / 第4页 / 正文"),
    ])

    evidence = _evidence(evidence_id)
    assert evidence["location_status"] == "reanchored"
    assert evidence["anchor_resolution"] == "quote"
    assert evidence["resolved_source_chunk_id"] == new_page_chunk
    assert evidence["resolved_source_chunk_id"] != old_chunk
    assert evidence["current_page_number"] == 3
    assert evidence["source_chunk_id"] == old_chunk
    assert other_page_chunk != new_page_chunk


def test_quote_resolution_never_crosses_source_files(knowledge_base):
    file_id, [old_chunk] = _seed_file("目标资料", [("唯一引文。", "目标资料 / 第1页 / 正文")])
    evidence_id = _add_evidence(file_id, old_chunk, "唯一引文。")
    _replace_chunks(file_id, [("没有目标引文。", "目标资料 / 第1页 / 正文")])
    other_file, _ = _seed_file("另一资料", [("唯一引文。", "另一资料 / 第1页 / 正文")])

    evidence = _evidence(evidence_id)
    assert evidence["source_file_id"] == file_id and other_file != file_id
    assert evidence["location_status"] == "changed"
    assert evidence["resolved_source_chunk_id"] is None


def test_overlapping_occurrences_in_one_replacement_chunk_are_ambiguous(knowledge_base):
    file_id, [old_chunk] = _seed_file("资料", [("aaaa", "资料 / 第3页 / 正文")])
    evidence_id = _add_evidence(file_id, old_chunk, "aaaa")
    _replace_chunks(file_id, [("aaaaa", "资料 / 第3页 / 新分段")])

    evidence = _evidence(evidence_id)
    assert evidence["location_status"] == "ambiguous"
    assert evidence["anchor_resolution"] == "ambiguous"
    assert evidence["resolved_source_chunk_id"] is None


def test_changed_original_chunk_remains_comparison_target_without_quote(knowledge_base):
    file_id, [chunk_id] = _seed_file("资料", [("这里有待引用内容。", "资料 / 第2页 / 正文")])
    evidence_id = _add_evidence(file_id, chunk_id, "待引用内容。")
    with get_db_cursor(write=True) as cursor:
        cursor.execute("UPDATE chunks SET chunk_text=? WHERE id=?", ("来源已经编辑。", chunk_id))

    evidence = _evidence(evidence_id)
    assert evidence["location_status"] == "changed"
    assert evidence["anchor_resolution"] == "direct"
    assert evidence["resolved_source_chunk_id"] == chunk_id


def test_deleted_original_without_quote_match_has_no_stale_chunk_id(knowledge_base):
    file_id, [chunk_id] = _seed_file("资料", [("这里有待引用内容。", "资料 / 第2页 / 正文")])
    evidence_id = _add_evidence(file_id, chunk_id, "待引用内容。")
    replacement_id, = _replace_chunks(file_id, [("完全不同的内容。", "资料 / 第2页 / 正文")])

    evidence = _evidence(evidence_id)
    assert evidence["location_status"] == "changed"
    assert evidence["anchor_resolution"] == "missing"
    assert evidence["resolved_source_chunk_id"] is None
    assert replacement_id != chunk_id


def test_current_direct_chunk_does_not_load_all_chunks_for_source_file(knowledge_base):
    file_id, [chunk_id] = _seed_file("资料", [("稳定引文。", "资料 / 第2页 / 正文")])
    evidence_id = _add_evidence(file_id, chunk_id, "稳定引文。")
    evidence = _evidence(evidence_id)

    with get_db_cursor() as cursor:
        statements = []
        cursor.connection.set_trace_callback(statements.append)
        try:
            resolved = evidence_states(cursor, [evidence])[0]
        finally:
            cursor.connection.set_trace_callback(None)

    assert resolved["location_status"] == "current"
    assert resolved["resolved_source_chunk_id"] == chunk_id
    assert not any("WHERE c.file_id IN" in sql for sql in statements)
