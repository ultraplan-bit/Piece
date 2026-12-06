"""MinerU 4.1+ 本地 Tasks API 客户端，不加载或部署模型。

官方契约：https://github.com/opendatalab/MinerU/blob/mineru-4.1.0-released/docs/zh/usage/tasks.md
POST JSON 清单 → PUT 原始文件 → GET 任务状态 → 下载 default ZIP。
逐页读取服务生成的 markdown.md，保留公式、表格和原始页码。
"""

import json
import logging
import re
import tempfile
import time
import zipfile
from html import escape
from pathlib import Path
from typing import Callable, Generator, Optional
from urllib.parse import quote

import httpx

from ..settings import get_ocr_config
from ..utils import wait_for_stop
from .converter import store_image
from .mineru_client import MineruError
from .ocr_client import OcrPageData
from .parser_helper import run_parser

logger = logging.getLogger(__name__)
API_PATH = "/v1/tasks"
POLL_INTERVAL = 1.0
# 官方 ZIP 将图片物化为 images/page_<页>_<块>.<扩展名>。
_IMAGE_REF = re.compile(r'''(?:src=["']|!\[[^\]]*\]\(\s*<?)(images/[^\s"'<>\)]+)''')


class MineruLocalClient:
    """阻塞 HTTP 客户端，调用方在线程中执行；每次请求解析一个文件。"""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 7200.0):
        base_url = base_url.strip().rstrip("/")
        self._tasks_url = base_url if base_url.endswith(API_PATH) else f"{base_url}{API_PATH}"
        api_url = httpx.URL(self._tasks_url)
        self._origin = (api_url.scheme, api_url.host, api_url.port)
        self._key = api_key.strip()
        self._timeout = timeout
        self._client = httpx.Client(
            timeout=60.0, follow_redirects=True, event_hooks={"request": [self._authorize]},
        )

    def _authorize(self, request: httpx.Request) -> None:
        """重定向也重新判断来源，服务密钥只发给 API 同源地址。"""
        if not self._key:
            return
        value = f"Bearer {self._key}"
        origin = (request.url.scheme, request.url.host, request.url.port)
        if origin == self._origin:
            request.headers.setdefault("Authorization", value)
        elif request.headers.get("Authorization") == value:
            del request.headers["Authorization"]

    def close(self) -> None:
        self._client.close()

    @staticmethod
    def _check_response(response: httpx.Response) -> None:
        if response.is_success:
            return
        try:
            payload = response.json()
            error = payload.get("error") if isinstance(payload, dict) else None
            detail = f"{error.get('code', '')}: {error.get('message', '')}" if isinstance(error, dict) else response.text[:500]
        except ValueError:
            detail = response.text[:500]
        if response.status_code in (401, 403):
            raise MineruError(f"MinerU 本地服务认证失败 ({response.status_code})，请检查 API Key")
        raise MineruError(f"MinerU 本地服务请求失败 ({response.status_code}): {detail}")

    @classmethod
    def _json(cls, response: httpx.Response) -> dict:
        cls._check_response(response)
        try:
            payload = response.json()
        except ValueError as exc:
            raise MineruError("MinerU 本地服务未返回有效 JSON") from exc
        if not isinstance(payload, dict):
            raise MineruError("MinerU 本地服务响应必须为 JSON 对象")
        return payload

    @staticmethod
    def _file(snapshot: dict, file_id: Optional[str] = None) -> dict:
        files = snapshot.get("files")
        if isinstance(files, list):
            if file_id is None and len(files) == 1 and isinstance(files[0], dict):
                item = files[0]
                if isinstance(item.get("file_id"), str) and item["file_id"]:
                    return item
            elif file_id is not None:
                for item in files:
                    if isinstance(item, dict) and item.get("file_id") == file_id:
                        return item
        raise MineruError("MinerU 本地服务响应缺少对应 file_id 的文件状态")

    def _cancel(self, task_url: str) -> None:
        try:
            response = self._client.post(f"{task_url}/cancel", timeout=5.0)
            if response.status_code != 409:
                self._check_response(response)
        except (httpx.HTTPError, MineruError) as exc:
            logger.warning("[MinerU 本地] 取消远端任务失败: %s", exc)

    def parse_file(
        self, file_path: Path, dest_zip_path: Path, *, tier: str = "auto",
        ocr_mode: str = "auto", stop_check: Optional[Callable[[], bool]] = None,
    ) -> None:
        """完成一个 Tasks 请求；超时和停止时尝试取消远端任务。"""
        deadline = time.monotonic() + self._timeout
        task_url = None
        terminal = False

        def remaining() -> float:
            if stop_check is not None and stop_check():
                raise MineruError("任务已取消")
            seconds = deadline - time.monotonic()
            if seconds <= 0:
                raise MineruError(f"MinerU 本地任务超时（{self._timeout:g} 秒）")
            return seconds

        try:
            body = {"files": [{"file_name": file_path.name, "bytes": file_path.stat().st_size}],
                    "ocr_mode": ocr_mode, "output_formats": ["default"]}
            if tier != "auto":
                body["tier"] = tier
            snapshot = self._json(self._client.post(
                self._tasks_url, json=body, timeout=min(60.0, remaining()),
            ))
            task_id = snapshot.get("task_id")
            if not isinstance(task_id, str) or not task_id:
                raise MineruError("MinerU 本地服务响应缺少 task_id，请确认使用 4.1+ /v1/tasks 接口")
            task_url = f"{self._tasks_url}/{quote(task_id, safe='')}"
            item = self._file(snapshot)
            file_id = item["file_id"]
            uploaded = False
            # 创建回执即使已完成也没有 result_url，始终 GET 一次完整快照。
            is_detail = False
            while True:
                remaining()
                state = item.get("status")
                if state in {"failed", "canceled"}:
                    terminal = True
                    error = item.get("error") or snapshot.get("error") or {}
                    detail = f"{error.get('code', '')}: {error.get('message', '')}" if isinstance(error, dict) else str(error)
                    raise MineruError(f"MinerU 本地任务{'已取消' if state == 'canceled' else '失败'}: {detail}")
                if state == "completed" and is_detail:
                    terminal = True
                    result_url = item.get("result_url")
                    if not isinstance(result_url, str) or not result_url:
                        raise MineruError("MinerU 本地任务完成但缺少 result_url")
                    break
                if state not in {"waiting-file", "pending", "running", "completed"}:
                    raise MineruError(f"MinerU 本地任务状态异常: {state}")
                upload = item.get("upload")
                if state == "waiting-file" and upload is not None and not uploaded:
                    if not isinstance(upload, dict) or not isinstance(upload.get("url"), str):
                        raise MineruError("MinerU 本地服务 upload.url 格式错误")
                    headers = upload.get("headers", {})
                    if not isinstance(headers, dict) or any(
                        not isinstance(k, str) or not isinstance(v, str) for k, v in headers.items()
                    ):
                        raise MineruError("MinerU 本地服务 upload.headers 格式错误")
                    with file_path.open("rb") as source:
                        response = self._client.put(
                            upload["url"], content=source,
                            headers={"Content-Length": str(file_path.stat().st_size), **headers},
                            timeout=min(60.0, remaining()),
                        )
                    self._check_response(response)
                    uploaded = True
                if is_detail and wait_for_stop(stop_check, min(POLL_INTERVAL, remaining())):
                    raise MineruError("任务已取消")
                snapshot = self._json(self._client.get(task_url, timeout=min(60.0, remaining())))
                if snapshot.get("task_id") != task_id:
                    raise MineruError("MinerU 本地服务返回的 task_id 不匹配")
                item = self._file(snapshot, file_id)
                is_detail = True

            dest_zip_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = dest_zip_path.with_suffix(".zip.tmp")
            try:
                with self._client.stream("GET", result_url, timeout=min(60.0, remaining())) as response:
                    if not response.is_success:
                        response.read()
                    self._check_response(response)
                    with temporary.open("wb") as output:
                        for chunk in response.iter_bytes():
                            remaining()
                            output.write(chunk)
                remaining()
                temporary.replace(dest_zip_path)
            finally:
                temporary.unlink(missing_ok=True)
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise MineruError(f"调用 MinerU 本地服务失败: {exc}") from exc
        finally:
            if task_url is not None and not terminal:
                self._cancel(task_url)


def _read_page(archive: zipfile.ZipFile, image_dir: Path) -> str:
    """读取单页官方产物，插图按内容命名，避免分任务的同名图片覆盖。"""
    try:
        text = archive.read("markdown.md").decode("utf-8")
        structured = json.loads(archive.read("structured_content.json").decode("utf-8"))
    except (KeyError, ValueError) as exc:
        raise MineruError("MinerU 本地结果缺少有效 markdown.md / structured_content.json") from exc
    pages = structured.get("pages") if isinstance(structured, dict) else None
    if not isinstance(pages, list) or len(pages) != 1 or not isinstance(pages[0], dict) or pages[0].get("page_idx") != 0:
        raise MineruError("MinerU 本地结果页数或页码不符，期望一个 page_idx=0 的页面")
    members = set(archive.namelist())
    for member in sorted(set(_IMAGE_REF.findall(text)), key=len, reverse=True):
        if member not in members:
            raise MineruError(f"MinerU 本地结果缺少引用的图片: {member}")
        extension = Path(member).suffix.lstrip(".").lower()
        if extension not in {"png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "svg"}:
            raise MineruError(f"MinerU 本地结果图片格式不支持: {extension}")
        name = store_image(image_dir, archive.read(member), extension)
        reference = escape(f"{image_dir.name}/{name}", quote=True)
        # 工作目录名可能含空格、括号，HTML src 与项目渲染/插图读取路径一致。
        text = re.sub(
            r"!\[([^\]]*)\]\(\s*<?" + re.escape(member) + r">?\s*\)",
            lambda match: f'<img src="{reference}" alt="{escape(match[1], quote=True)}">',
            text,
        )
        text = text.replace(member, reference)
    return text


def iter_mineru_local_pdf_pages(
    file_path: Path, image_dir: Path,
    on_parse_progress: Optional[Callable[[int, int], None]] = None,
    stop_check: Optional[Callable[[], bool]] = None,
) -> Generator[OcrPageData, None, None]:
    config = get_ocr_config()
    client = MineruLocalClient(config.mineru_local_base_url, config.mineru_local_api_key, config.mineru_local_timeout)

    def check_stop():
        if stop_check is not None and stop_check():
            raise MineruError("任务已取消")

    try:
        check_stop()
        total_pages = run_parser("page_count", file_path, stop_check=stop_check)
        if total_pages <= 0:
            raise MineruError("PDF 没有可解析的页面")
        with tempfile.TemporaryDirectory(prefix="piece-mineru-local-") as directory:
            part = Path(directory) / "page.pdf"
            result_path = Path(directory) / "result.zip"
            for page_number in range(1, total_pages + 1):
                check_stop()
                source = file_path
                if total_pages > 1:
                    run_parser("extract_pages", file_path, page_number, page_number, part, stop_check=stop_check)
                    source = part
                client.parse_file(source, result_path, tier=config.mineru_local_tier,
                                  ocr_mode=config.mineru_local_ocr_mode, stop_check=stop_check)
                check_stop()
                try:
                    with zipfile.ZipFile(result_path) as archive:
                        page_text = _read_page(archive, image_dir)
                except zipfile.BadZipFile as exc:
                    raise MineruError("MinerU 本地服务返回的结果不是有效 ZIP") from exc
                check_stop()
                logger.info("[MinerU 本地] 已解析 %s/%s", page_number, total_pages)
                if on_parse_progress is not None:
                    on_parse_progress(page_number, total_pages)
                yield OcrPageData(page_number, total_pages, page_text, {})
    finally:
        client.close()


def test_mineru_local_connection(
    base_url: str, api_key: str = "", timeout: float = 7200.0,
    tier: str = "auto", ocr_mode: str = "auto",
) -> tuple[bool, str]:
    """用户显式测试时，用探针图片验证 Tasks、认证与结果下载全链路。"""
    if not base_url.strip():
        return False, "请填写 MinerU 本地服务地址"
    client = MineruLocalClient(base_url, api_key, timeout)
    try:
        with tempfile.TemporaryDirectory(prefix="piece-mineru-local-probe-") as directory:
            root = Path(directory)
            source = root / "probe.jpg"
            source.write_bytes(run_parser("probe_image"))
            client.parse_file(source, root / "result.zip", tier=tier, ocr_mode=ocr_mode)
            with zipfile.ZipFile(root / "result.zip") as archive:
                _read_page(archive, root / "images")
        return True, "连接成功"
    except (MineruError, zipfile.BadZipFile) as exc:
        return False, str(exc)
    finally:
        client.close()
