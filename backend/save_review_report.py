import json
import asyncio

from pathlib import Path

from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal
from backend.app.models.document import Document
from backend.app.models.review_report import ReviewReport


REPORT_FILE = Path(
    "docs/reports/tarc_abstract_review.json"
)


async def main():
    print("\n========== 保存 AI 审查报告 ==========")

    if not REPORT_FILE.exists():
        print("审查报告文件不存在：", REPORT_FILE)
        return

    with REPORT_FILE.open("r", encoding="utf-8") as f:
        report_data = json.load(f)

    review = report_data.get("review")
    usage = report_data.get("usage", {})

    if not isinstance(review, dict):
        print("报告格式不正确")
        return

    model_name = usage.get("model")

    if not model_name:
        print("报告缺少模型名称")
        return

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Document).where(
                Document.id == 1
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            print("没有找到文档 ID 1")
            return

        report = ReviewReport(
            user_id=document.user_id,
            document_id=document.id,
            review_type="paper_abstract",
            status="completed",
            model_name=model_name,
            report_json=json.dumps(
                review,
                ensure_ascii=False,
            ),
            prompt_tokens=usage.get(
                "prompt_tokens", 0
            ),
            completion_tokens=usage.get(
                "completion_tokens", 0
            ),
            total_tokens=usage.get(
                "total_tokens", 0
            ),
        )

        try:
            db.add(report)

            await db.commit()

            await db.refresh(report)

            print("\n报告保存成功！")

            print("报告 ID：", report.id)
            print("用户 ID：", report.user_id)
            print("文档 ID：", report.document_id)
            print("模型：", report.model_name)
            print("输入 Token：", report.prompt_tokens)
            print("输出 Token：", report.completion_tokens)
            print("总 Token：", report.total_tokens)

        except Exception:
            await db.rollback()
            raise

    print("\n========== 保存完成 ==========")


if __name__ == "__main__":
    asyncio.run(main())
