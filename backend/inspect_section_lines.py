
import asyncio
import re

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document


async def main():

    async with AsyncSessionLocal() as db:

        result = await db.execute(
            select(Document).where(Document.id == 1)
        )

        document = result.scalar_one_or_none()

        if not document:
            print("没有找到 TARC.pdf")
            return

        lines = (document.extracted_text or "").splitlines()

        print("\n========== 论文前 100 行 ==========")

        for i, line in enumerate(lines[:100], 1):
            line = line.strip()

            if line:
                print(f"{i}: {line[:180]}")

        print("\n========== 疑似章节标题 ==========")

        pattern = re.compile(
            r"^\s*(?:"
            r"\d+(?:\.\d+)*"
            r"|[IVXLCDM]+"
            r")?[.)]?\s*"
            r"(abstract|introduction|related work|"
            r"methodology|method|proposed method|"
            r"experiments?|experimental setup|"
            r"results?|discussion|conclusions?|"
            r"references|bibliography|appendix)"
            r"\s*[:.]?\s*$",
            re.IGNORECASE
        )

        for i, line in enumerate(lines, 1):

            cleaned = re.sub(r"\s+", " ", line).strip()

            if pattern.match(cleaned):
                print(f"{i}: {cleaned}")

        print("\n========== 论文末尾 100 行 ==========")

        for i, line in enumerate(lines[-100:], len(lines) - 99):

            cleaned = line.strip()

            if cleaned:
                print(f"{i}: {cleaned[:180]}")


if __name__ == "__main__":
    asyncio.run(main())
