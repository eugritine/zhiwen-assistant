
from pathlib import Path

from backend.app.document.pdf_parser import parse_pdf
from backend.app.document.docx_parser import parse_docx


def parse_document(file_path: str) -> dict:
    """
    根据文件类型自动选择解析器。
    """

    path = Path(file_path)

    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return parse_pdf(file_path)

    if suffix == ".docx":
        return parse_docx(file_path)

    raise ValueError(
        "暂不支持该文件格式，仅支持 PDF 和 DOCX"
    )
