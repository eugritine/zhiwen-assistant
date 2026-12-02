
import asyncio

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document

from backend.app.services.paper_structure import extract_sections


async def main():

    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Document).where(
                Document.id == 1
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            print("没有找到 TARC.pdf")
            return

        text = document.extracted_text or ""

        result = extract_sections(text)

        print("\n========== TARC 论文结构分析 ==========")

        print("论文文件：", document.file_name)

        print(
            "原文字符数：",
            len(text)
        )

        print(
            "识别章节数量：",
            result["recognized_count"]
        )

        print("\n========== 标题候选内容 ==========")

        print(
            result["title_candidate"][:500]
        )

        print("\n========== 章节识别结果 ==========")

        for section in result["sections"]:

            print("\n章节：", section["section_name"])

            print("标题：", section["heading"])

            print(
                "原文位置：",
                section["start_char"],
                "-",
                section["end_char"]
            )

            print(
                "章节字符数：",
                section["char_count"]
            )

            print(
                "内容预览：",
                section["content"][:200].replace("\n", " ")
            )

        print("\n========== 章节统计 ==========")

        for name, count in result["section_summary"].items():

            print(name, ":", count)

        expected = [
            "abstract",
            "introduction",
            "method",
            "experiments",
            "results",
            "conclusion",
            "references",
        ]

        print("\n========== 重点章节检查 ==========")

        for name in expected:

            found = result["section_summary"].get(name, 0)

            print(
                name,
                ":",
                "已识别" if found else "未识别"
            )


if __name__ == "__main__":
    asyncio.run(main())
