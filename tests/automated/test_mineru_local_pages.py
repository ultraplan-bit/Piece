"""MinerU 本地结果接入：真实 PDF 切页、官方 ZIP、页码及资源落盘。"""

import json
import threading
import zipfile

import pymupdf
import pytest

from indexing import settings
from indexing.services import mineru_local_client as local, processor
from indexing.services.mineru_client import MineruError


def _zip(path, text, *, pages=None, image=b"image"):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("markdown.md", text)
        archive.writestr("structured_content.json", json.dumps({
            "pages": [{"page_idx": 0, "blocks": []}] if pages is None else pages,
            "is_full_document": True,
        }))
        archive.writestr("images/page_0_image_1.png", image)
        archive.writestr("images/unused.png", b"unused")


def _source(tmp_path):
    source = tmp_path / "中文.pdf"
    with pymupdf.open() as document:
        for index in range(3):
            page = document.new_page()
            if index != 1:
                page.insert_text((72, 72), f"Page {index + 1}")
        document.save(source)
    return source


def test_processor_preserves_markdown_blank_pages_images_and_progress(tmp_path, monkeypatch, parser_helpers):
    monkeypatch.setattr(settings, "_settings", settings.AppSettings(ocr=settings.OcrSettings(
        provider="mineru_local", mineru_local_tier="basic", mineru_local_ocr_mode="ocr",
    )))
    seen = []
    clients = []

    class Client:
        def __init__(self, *args):
            clients.append(self)
            self.closed = False

        def close(self):
            self.closed = True

        def parse_file(self, source, dest, **options):
            assert options["tier"] == "basic" and options["ocr_mode"] == "ocr"
            with pymupdf.open(source) as pdf:
                assert len(pdf) == 1
                text = pdf[0].get_text().strip()
            seen.append(source)
            markdown = (f"# {text}\n\n$$x^2$$\n\n<table><tr><td>表格</td></tr></table>\n\n"
                        '![图](images/page_0_image_1.png)') if text else ""
            _zip(dest, markdown, image=text.encode())

    monkeypatch.setattr(local, "MineruLocalClient", Client)
    working = tmp_path / "working" / "报告 (1).md"
    progress = []
    result = list(processor._iter_pdf_source_pages(
        _source(tmp_path), working, on_parse_progress=lambda current, total: progress.append((current, total)),
    ))
    assert [(page.page_number, page.total_pages) for page in result] == [(1, 3), (2, 3), (3, 3)]
    assert result[1].page_text == ""
    assert progress == [(1, 3), (2, 3), (3, 3)]
    for page in (result[0], result[2]):
        assert "$$x^2$$" in page.page_text and "<table>" in page.page_text
        assert "images/page_0_image_1.png" not in page.page_text
        assert f'<img src="{working.stem}/image-' in page.page_text
        from app.ui.components import _absolutize_image_srcs
        from urllib.parse import quote
        assert "/working/" + quote(working.stem) + "/image-" in _absolutize_image_srcs(page.page_text)
    images = list((working.parent / working.stem).iterdir())
    assert {image.read_bytes() for image in images} == {b"Page 1", b"Page 3"}
    assert all(not path.parent.exists() for path in seen)
    assert clients[0].closed


@pytest.mark.parametrize("pages", [[], [{"page_idx": 3}], [{"page_idx": 0}, {"page_idx": 1}]])
def test_invalid_page_alignment_is_rejected(tmp_path, pages):
    result = tmp_path / "result.zip"
    _zip(result, "text", pages=pages)
    with zipfile.ZipFile(result) as archive, pytest.raises(MineruError, match="页数或页码"):
        local._read_page(archive, tmp_path / "images")


@pytest.mark.parametrize("text", ['<img src="images/missing.png">', "![图](images/missing.png)"])
def test_missing_image_is_reported_instead_of_leaving_a_broken_reference(tmp_path, text):
    result = tmp_path / "result.zip"
    _zip(result, text)
    with zipfile.ZipFile(result) as archive, pytest.raises(MineruError, match="缺少引用的图片"):
        local._read_page(archive, tmp_path / "images")


def test_bad_zip_or_cancel_closes_client_and_removes_temporary_files(tmp_path, monkeypatch, parser_helpers):
    monkeypatch.setattr(settings, "_settings", settings.AppSettings(ocr=settings.OcrSettings(provider="mineru_local")))
    source = _source(tmp_path)
    stopped = threading.Event()
    clients = []

    class Client:
        def __init__(self, *args):
            self.closed = False
            clients.append(self)

        def close(self):
            self.closed = True

        def parse_file(self, source, dest, **options):
            self.directory = dest.parent
            dest.write_bytes(b"bad zip")

    monkeypatch.setattr(local, "MineruLocalClient", Client)
    with pytest.raises(MineruError, match="ZIP"):
        list(local.iter_mineru_local_pdf_pages(source, tmp_path / "images"))
    assert clients[0].closed and not clients[0].directory.exists()
    stopped.set()
    with pytest.raises(MineruError, match="取消"):
        list(local.iter_mineru_local_pdf_pages(source, tmp_path / "images", stop_check=stopped.is_set))
    assert clients[1].closed


def test_manual_probe_validates_zip_and_passes_selected_options(tmp_path, monkeypatch, parser_helpers):
    seen = []

    class Client:
        def __init__(self, *args):
            pass

        def close(self):
            pass

        def parse_file(self, source, dest, **options):
            seen.append(options)
            assert source.read_bytes().startswith(b"\xff\xd8")
            _zip(dest, "probe")

    monkeypatch.setattr(local, "MineruLocalClient", Client)
    assert local.test_mineru_local_connection("http://localhost:8000", tier="standard", ocr_mode="txt") == (True, "连接成功")
    assert seen == [{"tier": "standard", "ocr_mode": "txt"}]
    assert local.test_mineru_local_connection("")[0] is False
