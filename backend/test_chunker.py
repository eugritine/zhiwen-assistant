
import asyncio

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document
from backend.app.services.text_chunker import chunk_text


async def main():

    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Document).where(
                Document.id == 1
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            print("没有找到 ID 为 1 的文档")
            return

        text = document.extracted_text or ""

        chunks = chunk_text(
            text=text,
            max_chars=6000,
            overlap=500,
        )

        print("\n========== TARC 论文分块报告 ==========")

        print("论文名称：", document.file_name)
        print("原文字符数：", len(text))
        print("分块数量：", len(chunks))

        print("\n========== 分块详情 ==========")

        for chunk in chunks:

            print(
                f"\nChunk {chunk['chunk_index'] + 1}"
            )

            print(
                "原文位置：",
                chunk["start_char"],
                "-",
                chunk["end_char"],
            )

            print(
                "字符数量：",
                chunk["char_count"],
            )

            print(
                "内容预览：",
                chunk["content"][:150].replace("\n", " "),
            )

        print("\n========== 分块检查 ==========")

        print(
            "最大块长度：",
            max(
                (item["char_count"] for item in chunks),
                default=0,
            ),
        )

        print(
            "分块结果：",
            "PASS" if all(
                item["char_count"] <= 6000
                for item in chunks
            ) else "FAIL",
        )


if __name__ == "__main__":
    asyncio.run(main())
