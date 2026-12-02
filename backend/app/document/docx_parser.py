
from pathlib import Path
from docx import Document


def parse_docx(file_path: str) -> dict:
    """
    解析 Word 文件，提取段落和表格内容。
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("Word 文件不存在")

    if path.suffix.lower() != ".docx":
        raise ValueError("文件格式不是 DOCX")

    document = Document(str(path))

    paragraphs = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()

        if text:
            paragraphs.append(text)

    tables = []

    for table in document.tables:
        rows = []

        for row in table.rows:
            rows.append([
                cell.text.strip()
                for cell in row.cells
            ])

        tables.append(rows)

    full_text = "\n".join(paragraphs)

    return {
        "file_name": path.name,
        "file_type": "docx",
        "paragraph_count": len(paragraphs),
        "word_count": len(full_text),
        "content": full_text,
        "paragraphs": paragraphs,
        "tables": tables
    }
