
import asyncio
import re

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document


KEYWORDS = [
    "abstract",
    "introduction",
    "related work",
    "method",
    "experiment",
    "result",
    "discussion",
    "conclusion",
    "reference",
    "appendix",
]


async def main():

    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Document).where(Document.id == 1)
        )

        document = result.scalar_one_or_none()

        if document is None:
            print("没有找到 TARC.pdf")
            return

        text = document.extracted_text or ""

        print("========== 标题格式诊断 ==========")

        for index, line in enumerate(text.splitlines(), 1):

            cleaned = re.sub(r"\s+", " ", line).strip()

            if not cleaned:
                continue

            lower = cleaned.lower()

            if any(keyword in lower for keyword in KEYWORDS):

                print(
                    f"\n第 {index} 行：{cleaned[:200]}"
                )

        print("\n========== 文档末尾 40 行 ==========")

        lines = text.splitlines()

        for index, line in enumerate(lines[-40:], 1):

            print(
                f"{index}: {line[:200]}"
            )


if __name__ == "__main__":
    asyncio.run(main())
