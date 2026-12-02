
import asyncio
import json

from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document

from backend.app.services.paper_structure import extract_sections
from backend.app.services.paper_review import review_paper_section


async def main():

    print("\n========== TARC 论文 AI 审查 ==========")

    # 1. 从 MySQL 读取论文
    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Document).where(Document.id == 1)
        )

        document = result.scalar_one_or_none()

        if document is None:
            print("没有找到文档 ID 1")
            return

        paper_text = document.extracted_text or ""

    print("论文名称：", document.file_name)
    print("正文长度：", len(paper_text))

    # 2. 识别论文结构
    structure = extract_sections(paper_text)

    # 3. 提取 Abstract
    abstract = next(
        (
            item for item in structure["sections"]
            if item["section_name"] == "abstract"
        ),
        None,
    )

    if abstract is None:
        print("没有识别到 Abstract，暂时无法审查")
        return

    abstract_text = abstract["content"]

    print("摘要字符数：", len(abstract_text))

    if not abstract_text.strip():
        print("摘要内容为空")
        return

    # 4. 调用 DeepSeek
    print("\n正在调用 DeepSeek 审查摘要，请稍候...")

    result = await review_paper_section(
        section_name="Abstract",
        section_content=abstract_text,
    )

    # 5. 输出审查报告
    report = result["review"]

    print("\n========== AI 审查结果 ==========")

    print("\n总体评价：")
    print(report.get("overall_assessment", ""))

    print("\n论文优点：")

    for item in report.get("strengths", []):
        print("-", item)

    print("\n发现的问题：")

    for index, issue in enumerate(
        report.get("issues", []), 1
    ):

        print(f"\n问题 {index}")

        print("类别：", issue.get("category"))
        print("严重程度：", issue.get("severity"))
        print("问题：", issue.get("problem"))
        print("证据：", issue.get("evidence"))
        print("原因：", issue.get("reason"))
        print("建议：", issue.get("suggestion"))

    print("\n无法判断的事项：")

    for item in report.get("limitations", []):
        print("-", item)

    print("\n审查结论：")
    print(report.get("conclusion", ""))

    print("\n========== Token 消耗 ==========")

    print(json.dumps(
        result["usage"],
        ensure_ascii=False,
        indent=2,
    ))

    # 6. 保存本地审查结果
    output_dir = Path("docs/reports")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "tarc_abstract_review.json"

    output_file.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n审查报告已保存：", output_file)


if __name__ == "__main__":
    asyncio.run(main())
