"""精简转换依赖后，Word 正文和 Excel 表格仍可导入。"""

import zipfile

from openpyxl import Workbook

from indexing.services.converter import convert_to_markdown


def test_docx_text_conversion(tmp_path):
    source = tmp_path / "笔记.docx"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>',
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            '</Relationships>',
        )
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>保留 Word 正文</w:t></w:r></w:p></w:body></w:document>',
        )

    assert "保留 Word 正文" in convert_to_markdown(source)


def test_xlsx_sheets_and_cells_conversion(tmp_path):
    source = tmp_path / "统计.xlsx"
    workbook = Workbook()
    workbook.active.title = "第一张表"
    workbook.active.append(["项目", "数量"])
    workbook.active.append(["知识卡片", 42])
    workbook.create_sheet("第二张表").append(["补充说明"])
    workbook.save(source)
    workbook.close()

    content = convert_to_markdown(source)

    for expected in ("## 第一张表", "## 第二张表", "项目", "数量", "知识卡片", "42", "补充说明"):
        assert expected in content
