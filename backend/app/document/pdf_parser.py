
from pathlib import Path
from pypdf import PdfReader


def parse_pdf(file_path: str) -> dict:
    """
    解析 PDF 文件，提取每一页的文本。
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("PDF 文件不存在")

    if path.suffix.lower() != ".pdf":
        raise ValueError("文件格式不是 PDF")

    reader = PdfReader(str(path))

    if reader.is_encrypted:
        raise ValueError("暂不支持加密 PDF")

    pages = []
    full_text = []

    for index, page in enumerate(reader.pages):
        text = page.extract_text() or ""

        pages.append({
            "page_number": index + 1,
            "content": text.strip()
        })

        full_text.append(text.strip())

    content = "\n\n".join(full_text)

    return {
        "file_name": path.name,
        "file_type": "pdf",
        "page_count": len(pages),
        "word_count": len(content),
        "content": content,
        "pages": pages
    }
