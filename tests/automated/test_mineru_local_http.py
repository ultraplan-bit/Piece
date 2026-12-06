"""MinerU 4.1 Tasks 本地接口合同；HTTP 完全使用 MockTransport。"""

import json
import threading
from types import SimpleNamespace

import httpx
import pytest

from indexing.services import mineru_local_client as local
from indexing.services.mineru_client import MineruError

BASE = "http://127.0.0.1:8000/proxy"
TASK_URL = BASE + "/v1/tasks/job-1"
UPLOAD_URL = TASK_URL + "/uploads/file-1"
RESULT_URL = BASE + "/v1/files/file-1/content"


def _task(state="waiting-file", *, upload=None, result_url=None):
    item = {"file_id": "file-1", "file_name": "document.pdf", "status": state}
    if upload is not None:
        item["upload"] = upload
    if result_url is not None:
        item["result_url"] = result_url
    return {"task_id": "job-1", "status": state, "files": [item]}


def _upload(url=UPLOAD_URL):
    return {"url": url, "headers": {"Content-Type": "application/octet-stream", "X-Upload": "ticket"},
            "expires_at": 9999999999}


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "document.pdf"
    path.write_bytes(b"%PDF-1.4 contract fixture")
    return path


@pytest.fixture
def transport(monkeypatch):
    original = httpx.Client
    monkeypatch.setattr(local, "POLL_INTERVAL", 0.0)

    def install(handler):
        requests = []
        clients = []

        def record(request):
            requests.append(request)
            return handler(request)

        def client(**kwargs):
            instance = original(transport=httpx.MockTransport(record), **kwargs)
            clients.append(instance)
            return instance

        monkeypatch.setattr(local.httpx, "Client", client)
        return requests, clients

    return install


def _parse(source, destination, *, api_key="", timeout=30, **options):
    client = local.MineruLocalClient(BASE, api_key, timeout)
    try:
        client.parse_file(source, destination, **options)
    finally:
        client.close()


@pytest.mark.parametrize("tier", ["auto", "standard"])
def test_official_manifest_raw_upload_and_download(transport, source, tmp_path, tier):
    def handler(request):
        if request.method == "POST":
            assert str(request.url) == BASE + "/v1/tasks"
            body = json.loads(request.content)
            assert body["files"] == [{"file_name": source.name, "bytes": source.stat().st_size}]
            assert body["ocr_mode"] == "ocr"
            assert body["output_formats"] == ["default"]
            if tier == "auto":
                assert "tier" not in body
            else:
                assert body["tier"] == tier
            assert not {"backend", "lang_list", "manifest", "include_model_output"} & body.keys()
            return httpx.Response(202, json=_task(upload=_upload()))
        if request.method == "PUT":
            assert str(request.url) == UPLOAD_URL
            assert request.content == source.read_bytes()
            assert request.headers["Content-Type"] == "application/octet-stream"
            assert request.headers["X-Upload"] == "ticket"
            assert int(request.headers["Content-Length"]) == source.stat().st_size
            return httpx.Response(200, json={"task_id": "job-1", "file_id": "file-1", "status": "pending"})
        if str(request.url) == TASK_URL:
            return httpx.Response(200, json=_task("completed", result_url=RESULT_URL))
        assert str(request.url) == RESULT_URL
        return httpx.Response(200, content=b"zip")

    requests, clients = transport(handler)
    destination = tmp_path / "result.zip"
    _parse(source, destination, tier=tier, ocr_mode="ocr")
    assert destination.read_bytes() == b"zip"
    assert [r.method for r in requests] == ["POST", "PUT", "GET", "GET"]
    assert all("authorization" not in r.headers for r in requests)
    assert all(client.is_closed for client in clients)


def test_upload_can_arrive_later_and_result_is_matched_by_file_id(transport, source, tmp_path):
    polls = 0

    def handler(request):
        nonlocal polls
        if request.method == "POST":
            return httpx.Response(202, json=_task())
        if request.method == "PUT":
            return httpx.Response(204)
        if str(request.url) == TASK_URL:
            polls += 1
            if polls == 1:
                return httpx.Response(200, json=_task(upload=_upload()))
            payload = _task("completed", result_url=RESULT_URL)
            payload["files"].insert(0, {"file_id": "other", "file_name": source.name,
                                        "status": "completed", "result_url": BASE + "/wrong"})
            return httpx.Response(200, json=payload)
        assert str(request.url) == RESULT_URL
        return httpx.Response(200, content=b"correct result")

    requests, _ = transport(handler)
    destination = tmp_path / "result.zip"
    _parse(source, destination)
    assert destination.read_bytes() == b"correct result"
    assert sum(r.method == "PUT" for r in requests) == 1
    assert polls == 2


def test_completed_creation_still_queries_for_result_url(transport, source, tmp_path):
    def handler(request):
        if request.method == "POST":
            return httpx.Response(202, json=_task("completed"))
        if str(request.url) == TASK_URL:
            return httpx.Response(200, json=_task("completed", result_url=RESULT_URL))
        assert str(request.url) == RESULT_URL
        return httpx.Response(200, content=b"zip")

    requests, _ = transport(handler)
    _parse(source, tmp_path / "result.zip")
    assert [(r.method, str(r.url)) for r in requests] == [
        ("POST", BASE + "/v1/tasks"), ("GET", TASK_URL), ("GET", RESULT_URL),
    ]


@pytest.mark.parametrize("external_upload", [False, True])
def test_auth_is_limited_to_api_origin_even_after_redirects(transport, source, tmp_path, external_upload):
    external = "https://storage.invalid"

    def handler(request):
        url = str(request.url)
        if request.url.host == "127.0.0.1":
            assert request.headers["Authorization"] == "Bearer secret"
        else:
            assert "authorization" not in request.headers
        if request.method == "POST":
            return httpx.Response(202, json=_task(upload=_upload(external + "/upload" if external_upload else UPLOAD_URL)))
        if request.method == "PUT":
            assert request.headers["X-Upload"] == "ticket"
            return httpx.Response(200)
        if url == TASK_URL:
            return httpx.Response(200, json=_task("completed", result_url=RESULT_URL))
        if url == RESULT_URL:
            return httpx.Response(307, headers={"Location": external + "/result.zip"})
        assert url == external + "/result.zip"
        return httpx.Response(200, content=b"zip")

    transport(handler)
    _parse(source, tmp_path / "result.zip", api_key=" secret ")


@pytest.mark.parametrize("response", [
    httpx.Response(202, text="not JSON"),
    httpx.Response(202, json={"code": 0, "data": {"batch_id": "old-cloud"}}),
    httpx.Response(202, json={"task_id": "job-1", "status": "waiting-file", "files": []}),
])
def test_invalid_creation_is_not_retried(transport, source, tmp_path, response):
    requests, _ = transport(lambda request: response)
    destination = tmp_path / "result.zip"
    with pytest.raises(MineruError):
        _parse(source, destination)
    assert sum(r.method == "POST" and str(r.url) == BASE + "/v1/tasks" for r in requests) == 1
    assert all(r.method != "PUT" for r in requests)
    assert not destination.exists()


def test_failed_file_reports_official_error(transport, source, tmp_path):
    def handler(request):
        if request.method == "POST":
            return httpx.Response(202, json=_task("pending"))
        payload = _task("failed")
        payload["files"][0]["error"] = {"code": "parse_failed", "message": "model could not parse"}
        return httpx.Response(200, json=payload)

    transport(handler)
    with pytest.raises(MineruError, match="model could not parse"):
        _parse(source, tmp_path / "result.zip")


def test_creation_timeout_does_not_resubmit(transport, source, tmp_path):
    def handler(request):
        raise httpx.ReadTimeout("timed out", request=request)

    requests, _ = transport(handler)
    with pytest.raises(MineruError):
        _parse(source, tmp_path / "result.zip")
    assert len(requests) == 1


def test_cancellation_sends_cancel_for_created_task(transport, source, tmp_path):
    stopped = threading.Event()

    def handler(request):
        if request.method == "POST" and str(request.url).endswith("/cancel"):
            return httpx.Response(200, json=_task("canceled"))
        if request.method == "POST":
            return httpx.Response(202, json=_task("pending"))
        stopped.set()
        return httpx.Response(200, json=_task("running"))

    requests, _ = transport(handler)
    destination = tmp_path / "result.zip"
    with pytest.raises(MineruError, match="取消"):
        _parse(source, destination, stop_check=stopped.is_set)
    assert [(r.method, str(r.url)) for r in requests][-1] == ("POST", TASK_URL + "/cancel")
    assert not destination.exists()


def test_total_task_timeout_cancels_without_recreating(transport, source, tmp_path, monkeypatch):
    clock = {"now": 0.0}
    monkeypatch.setattr(local, "time", SimpleNamespace(monotonic=lambda: clock["now"]))

    def handler(request):
        if str(request.url).endswith("/cancel"):
            return httpx.Response(200, json=_task("canceled"))
        if request.method == "POST":
            return httpx.Response(202, json=_task("pending"))
        clock["now"] = 10.0
        return httpx.Response(200, json=_task("running"))

    requests, _ = transport(handler)
    with pytest.raises(MineruError, match="任务超时"):
        _parse(source, tmp_path / "result.zip", timeout=5)
    assert str(requests[-1].url) == TASK_URL + "/cancel"
    assert sum(str(r.url) == BASE + "/v1/tasks" for r in requests) == 1


def test_failed_download_removes_partial_file_and_preserves_existing_result(transport, source, tmp_path):
    class BrokenStream(httpx.SyncByteStream):
        def __iter__(self):
            yield b"partial"
            raise httpx.ReadError("interrupted download")

    def handler(request):
        if request.method == "POST":
            return httpx.Response(202, json=_task("pending"))
        if str(request.url) == TASK_URL:
            return httpx.Response(200, json=_task("completed", result_url=RESULT_URL))
        return httpx.Response(200, stream=BrokenStream())

    requests, _ = transport(handler)
    destination = tmp_path / "result.zip"
    destination.write_bytes(b"previous")
    with pytest.raises(MineruError, match="interrupted download"):
        _parse(source, destination)
    assert destination.read_bytes() == b"previous"
    assert not destination.with_suffix(".zip.tmp").exists()
    assert not any(str(r.url).endswith("/cancel") for r in requests)
