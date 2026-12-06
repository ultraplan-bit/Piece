"""PaddleOCR 本地接口合同：官方同步 JSON 协议和真实 PDF 逐页解析。"""

import base64
import json
import threading

import httpx
import pymupdf
import pytest

from indexing import settings
from indexing.services import paddle_local_client as local, processor
from indexing.services.ocr_client import OcrError


def _result(text="# 标题", images=None):
    return {
        "errorCode": 0, "errorMsg": "Success",
        "result": {"layoutParsingResults": [
            {"markdown": {"text": text, "images": images or {}}},
        ]},
    }


@pytest.fixture
def transport(monkeypatch):
    real_client = httpx.Client

    def install(handler):
        mock = httpx.MockTransport(handler)
        clients = []

        def client(**kwargs):
            instance = real_client(transport=mock, **kwargs)
            clients.append(instance)
            return instance

        def get(url, **kwargs):
            with real_client(transport=mock) as resource_client:
                return resource_client.get(url, **kwargs)

        monkeypatch.setattr(local.httpx, "Client", client)
        monkeypatch.setattr(local.httpx, "get", get)
        return clients

    return install


@pytest.mark.parametrize("address", [
    " http://127.0.0.1:8080/ ", "http://127.0.0.1:8080/layout-parsing/",
])
def test_official_local_json_contract_without_cloud_credentials(transport, address):
    requests = []
    transport(lambda request: (requests.append(request), httpx.Response(200, json=_result()))[1])
    client = local.PaddleLocalClient(address)
    try:
        assert client.parse(b"%PDF-1.4", optional_payload={
            "visualize": False, "useDocUnwarping": True,
            "file": "override", "fileType": 1,
        }) == [("# 标题", {})]
    finally:
        client.close()
    request, = requests
    assert request.method == "POST"
    assert str(request.url) == "http://127.0.0.1:8080/layout-parsing"
    assert request.headers["content-type"] == "application/json"
    assert "authorization" not in request.headers
    assert json.loads(request.content) == {
        "file": base64.b64encode(b"%PDF-1.4").decode(), "fileType": 0,
        "visualize": False, "useDocUnwarping": True,
    }


def test_optional_proxy_auth_and_image_urls_do_not_leak_key(transport):
    requests = []

    def handler(request):
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(200, json=_result())
        return httpx.Response(200, content=b"image bytes")

    transport(handler)
    client = local.PaddleLocalClient("http://localhost:8080", " secret ", timeout=42)
    try:
        client.parse(b"pdf")
        assert client.image_bytes("https://resources.invalid/a.png") == b"image bytes"
        assert client.image_bytes(base64.b64encode(b"inline").decode()) == b"inline"
        assert client.image_bytes("data:image/png;base64,aW5saW5l") == b"inline"
    finally:
        client.close()
    assert requests[0].headers["Authorization"] == "Bearer secret"
    assert requests[0].extensions["timeout"]["read"] == 42
    assert "authorization" not in requests[1].headers


@pytest.mark.parametrize("response,message", [
    (httpx.Response(401), "认证失败"),
    (httpx.Response(503, text="unavailable"), "503"),
    (httpx.Response(200, text="<html>wrong service</html>"), "JSON"),
    (httpx.Response(200, json=[]), "errorCode"),
    (httpx.Response(200, json={"data": {"jobId": "cloud"}}), "errorCode"),
    (httpx.Response(200, json={"errorCode": 500, "errorMsg": "inference failed"}), "inference failed"),
    (httpx.Response(200, json={"errorCode": 0, "result": {}}), "layoutParsingResults"),
    (httpx.Response(200, json={"errorCode": 0, "result": {"layoutParsingResults": [None]}}), "markdown.text"),
    (httpx.Response(200, json=_result(images={"imgs/x.png": 123})), "markdown.images"),
    (httpx.Response(200, json=_result(images={"": "aW1n"})), "markdown.images"),
])
def test_response_errors_are_reported(transport, response, message):
    transport(lambda request: response)
    client = local.PaddleLocalClient("http://localhost:8080")
    try:
        with pytest.raises(OcrError, match=message):
            client.parse(b"pdf")
    finally:
        client.close()


def test_timeout_and_invalid_image_data_are_reported(transport):
    def timeout(request):
        raise httpx.ReadTimeout("timed out", request=request)

    transport(timeout)
    client = local.PaddleLocalClient("http://localhost:8080")
    try:
        with pytest.raises(OcrError, match="timed out"):
            client.parse(b"pdf")
        with pytest.raises(OcrError, match="Base64"):
            client.image_bytes("not base64!")
        with pytest.raises(OcrError, match="空图片"):
            client.image_bytes("")
    finally:
        client.close()


def _pdf(tmp_path, pages):
    source = tmp_path / "中文 空格.pdf"
    with pymupdf.open() as document:
        for page in range(pages):
            document.new_page().insert_text((72, 72), f"Page {page + 1}")
        document.save(source)
    return source


def test_processor_routes_twelve_pages_with_images_and_global_progress(
    transport, tmp_path, monkeypatch, parser_helpers,
):
    source = _pdf(tmp_path, 12)
    working = tmp_path / "working" / "doc.md"
    monkeypatch.setattr(settings, "_settings", settings.AppSettings(ocr=settings.OcrSettings(
        provider="paddle_local", paddle_local_base_url="http://localhost:8080",
        payload=settings.OcrOptionalPayload(use_doc_unwarping=True),
    )))
    seen = []

    def handler(request):
        body = json.loads(request.content)
        assert body["fileType"] == 0 and body["useDocUnwarping"] is True
        assert "model" not in body and "optionalPayload" not in body
        with pymupdf.open(stream=base64.b64decode(body["file"]), filetype="pdf") as doc:
            assert len(doc) == 1
            text = doc[0].get_text().strip()
        seen.append(text)
        # 独立请求返回相同图片路径，但内容不同，落盘不能串页。
        return httpx.Response(200, json=_result(
            f'{text} <img src="imgs/figure_0.png">',
            {"imgs/figure_0.png": base64.b64encode(text.encode()).decode()},
        ))

    clients = transport(handler)
    progress = []
    pages = list(processor._iter_pdf_source_pages(
        source, working, on_parse_progress=lambda done, total: progress.append((done, total)),
    ))
    assert seen == [f"Page {page}" for page in range(1, 13)]
    assert [(page.page_number, page.total_pages) for page in pages] == [(page, 12) for page in range(1, 13)]
    assert progress == [(page, 12) for page in range(1, 13)]
    assert len(list((working.parent / "doc").glob("*.png"))) == 12
    for page in pages:
        name, = page.images
        assert f'doc/{name}' in page.page_text
        assert (working.parent / "doc" / name).read_bytes() == f"Page {page.page_number}".encode()
    assert clients[0].is_closed


@pytest.mark.parametrize("cancel", [False, True])
def test_wrong_page_count_or_cancel_stops_and_cleans_up(
    transport, tmp_path, monkeypatch, parser_helpers, cancel,
):
    source = _pdf(tmp_path, 2)
    monkeypatch.setattr(settings, "_settings", settings.AppSettings(ocr=settings.OcrSettings(provider="paddle_local")))
    event = threading.Event()
    part_paths = []
    original = local.run_parser

    def run(operation, *args, **kwargs):
        if operation == "extract_pages":
            part_paths.append(args[-1])
        return original(operation, *args, **kwargs)

    monkeypatch.setattr(local, "run_parser", run)

    def handler(request):
        result = _result()
        if cancel:
            event.set()
        else:
            result["result"]["layoutParsingResults"] *= 2
        return httpx.Response(200, json=result)

    clients = transport(handler)
    with pytest.raises(OcrError, match="取消" if cancel else "页数不符"):
        list(local.iter_paddle_local_pdf_pages(source, tmp_path / "images", stop_check=event.is_set))
    assert part_paths and all(not path.parent.exists() for path in part_paths)
    assert clients[0].is_closed


def test_manual_connection_probe_uses_official_image_type(transport, parser_helpers):
    seen = []
    transport(lambda request: (seen.append(json.loads(request.content)), httpx.Response(200, json=_result()))[1])
    assert local.test_paddle_local_connection("http://localhost:8080") == (True, "连接成功")
    assert seen[0]["fileType"] == 1
    assert base64.b64decode(seen[0]["file"]).startswith(b"\xff\xd8")
    assert local.test_paddle_local_connection("") == (False, "请填写 PaddleOCR 本地服务地址")
