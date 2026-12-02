
import sys
from pathlib import Path

from backend.app.document.parser import parse_document


def main():
    if len(sys.argv) < 2:
        print("使用方法：python backend/test_parser.py 文件路径")
        return

    file_path = sys.argv[1]

    try:
        result = parse_document(file_path)

        print("\n========== 文档解析成功 ==========")
        print("文件名称：", result["file_name"])
        print("文件类型：", result["file_type"])
        print("文本长度：", result["word_count"])
        print("\n========== 正文预览 ==========")
        print(result["content"][:2000])

        if result["file_type"] == "pdf":
            print("\nPDF 页数：", result["page_count"])

        if result["file_type"] == "docx":
            print("\n段落数量：", result["paragraph_count"])
            print("表格数量：", len(result["tables"]))

    except Exception as error:
        print("解析失败：", type(error).__name__, str(error))


if __name__ == "__main__":
    main()
