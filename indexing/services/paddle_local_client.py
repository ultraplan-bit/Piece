"""PaddleOCR 官方本地服务：同步 POST /layout-parsing。

协议来源：
https://www.paddleocr.ai/latest/version3.x/pipeline_usage/PaddleOCR-VL.html
https://www.paddleocr.ai/latest/version3.x/pipeline_usage/PP-StructureV3.html

JSON 上传 Base64 文件；结果位于 result.layoutParsingResults，
markdown.images 默认返回 Base64，也可能是服务端配置的资源 URL。
"""

import base64
import binascii
import logging
import tempfile
from pathlib import Path
from typing import Callable, Generator, Optional

import httpx

from ..settings import get_ocr_config
from .converter import store_image
from .ocr_client import OcrError, OcrPageData
from .parser_helper import run_parser

logger = logging.getLogger(__name__)
API_PATH = "/layout-parsing"


class PaddleLocalClient:
    """调用已经部署的 PaddleOCR-VL / PP-StructureV3 服务，不加载模型。"""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 300.0):
        base_url = base_url.strip().rstrip("/")
        self._url = base_url if base_url.endswith(API_PATH) else f"{base_url}{API_PATH}"
        self._timeout = timeout
        headers = {"Authorization": f"Bearer {api_key.strip()}"} if api_key.strip() else {}
        self._client = httpx.Client(timeout=timeout, headers=headers)

    def close(self) -> None:
        self._client.close()

    def parse(
        self, content: bytes, file_type: int = 0, optional_payload: Optional[dict] = None,
    ) -> list[tuple[str, dict[str, str]]]:
        """fileType: 0=PDF，1=图片；解析参数直接放在 JSON 顶层。"""
        body = dict(optional_payload or {})
        # 文件和类型由调用方确定，不能被 extra_payload 替换。
        body.update(file=base64.b64encode(content).decode("ascii"), fileType=file_type)
        try:
            resp = self._client.post(self._url, json=body)
        except httpx.HTTPError as exc:
            raise OcrError(f"调用 PaddleOCR 本地服务失败: {exc}") from exc
        if resp.status_code in (401, 403):
            raise OcrError(f"PaddleOCR 本地服务认证失败 ({resp.status_code})，请检查 API Key")
        if not resp.is_success:
            raise OcrError(f"PaddleOCR 本地服务请求失败 ({resp.status_code}): {resp.text[:1000]}")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise OcrError("PaddleOCR 本地服务未返回有效 JSON") from exc
        if not isinstance(payload, dict) or "errorCode" not in payload:
            raise OcrError("PaddleOCR 本地服务响应缺少 errorCode，请检查 /layout-parsing 地址")
        if payload["errorCode"] != 0:
            raise OcrError(
                f"PaddleOCR 本地服务返回错误 (errorCode={payload['errorCode']}): "
                f"{payload.get('errorMsg') or '未知错误'}"
            )
        result = payload.get("result")
        pages = result.get("layoutParsingResults") if isinstance(result, dict) else None
        if not isinstance(pages, list) or not pages:
            raise OcrError("PaddleOCR 本地服务响应缺少 layoutParsingResults 页面结果")
        extracted = []
        for page in pages:
            markdown = page.get("markdown") if isinstance(page, dict) else None
            if not isinstance(markdown, dict) or not isinstance(markdown.get("text"), str):
                raise OcrError("PaddleOCR 本地服务页面结果缺少 markdown.text")
            images = markdown.get("images")
            if images is None:
                images = {}
            if not isinstance(images, dict) or any(
                not isinstance(key, str) or not key or not isinstance(value, str)
                for key, value in images.items()
            ):
                raise OcrError("PaddleOCR 本地服务 markdown.images 格式错误")
            extracted.append((markdown["text"], images))
        return extracted

    def image_bytes(self, value: str) -> bytes:
        """URL 资源不携带服务密钥；本地服务默认直接返回 Base64。"""
        if value.startswith(("http://", "https://")):
            try:
                resp = httpx.get(value, timeout=self._timeout, follow_redirects=True)
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise OcrError(f"下载 PaddleOCR 本地服务图片失败: {exc}") from exc
            return resp.content
        if value.startswith("data:image/") and ";base64," in value:
            value = value.split(",", 1)[1]
        try:
            content = base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise OcrError("PaddleOCR 本地服务图片不是有效 Base64") from exc
        if not content:
            raise OcrError("PaddleOCR 本地服务返回空图片")
        return content


def iter_paddle_local_pdf_pages(
    file_path: Path,
    image_dir: Path,
    on_parse_progress: Optional[Callable[[int, int], None]] = None,
    stop_check: Optional[Callable[[], bool]] = None,
) -> Generator[OcrPageData, None, None]:
    """逐页提交，避开本地服务默认的 PDF 前十页限制，并保留全局页码。"""
    config = get_ocr_config()
    client = PaddleLocalClient(
        config.paddle_local_base_url, config.paddle_local_api_key, config.paddle_local_timeout,
    )

    def check_stop():
        if stop_check is not None and stop_check():
            raise OcrError("任务已取消")

    try:
        check_stop()
        total_pages = run_parser("page_count", file_path, stop_check=stop_check)
        if total_pages <= 0:
            raise OcrError("PDF 没有可解析的页面")
        with tempfile.TemporaryDirectory(prefix="piece-paddle-local-") as directory:
            part = Path(directory) / "page.pdf"
            for page_number in range(1, total_pages + 1):
                check_stop()
                source = file_path
                if total_pages > 1:
                    run_parser(
                        "extract_pages", file_path, page_number, page_number, part,
                        stop_check=stop_check,
                    )
                    source = part
                pages = client.parse(source.read_bytes(), optional_payload=config.payload.to_payload())
                check_stop()
                if len(pages) != 1:
                    raise OcrError(
                        f"PaddleOCR 本地服务第 {page_number} 页返回页数不符: "
                        f"期望 1, 实际 {len(pages)}"
                    )
                page_text, images = pages[0]
                stored_images = {}
                for rel_path, value in images.items():
                    check_stop()
                    extension = Path(rel_path).suffix.lstrip(".").lower()
                    if extension not in {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff"}:
                        extension = "png"
                    # 使用现有内容哈希命名，避免逐页请求都返回同名插图而互相覆盖。
                    name = store_image(image_dir, client.image_bytes(value), extension)
                    page_text = page_text.replace(rel_path, f"{image_dir.name}/{name}")
                    stored_images[name] = rel_path
                check_stop()
                logger.info("[PaddleOCR 本地] 已解析 %s/%s", page_number, total_pages)
                if on_parse_progress is not None:
                    on_parse_progress(page_number, total_pages)
                yield OcrPageData(page_number, total_pages, page_text, stored_images)
    finally:
        client.close()


def test_paddle_local_connection(
    base_url: str, api_key: str = "", timeout: float = 300.0,
) -> tuple[bool, str]:
    """用户手动测试时，用现有探针图片验证本地解析接口和响应协议。"""
    if not base_url.strip():
        return False, "请填写 PaddleOCR 本地服务地址"
    client = PaddleLocalClient(base_url, api_key, timeout)
    try:
        client.parse(run_parser("probe_image"), file_type=1, optional_payload={"visualize": False})
        return True, "连接成功"
    except OcrError as exc:
        return False, str(exc)
    finally:
        client.close()
