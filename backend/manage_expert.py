"""本机查看真人润色内测申请；不收款、不向外发送文稿。"""
import argparse
import asyncio
from sqlalchemy import select
from backend.app.core.database import engine, AsyncSessionLocal, close_database
from backend.app.models import Base
from backend.app.models.expert import ExpertRequest


async def run(args):
    try:
        if args.action == "init":
            async with engine.begin() as connection:
                await connection.run_sync(lambda sync: Base.metadata.create_all(
                    sync, tables=[ExpertRequest.__table__], checkfirst=True))
            print("真人润色申请表已就绪，未修改原有表结构")
            return
        async with AsyncSessionLocal() as db:
            if args.action == "list":
                items = (await db.execute(select(ExpertRequest).order_by(ExpertRequest.created_at.desc()).limit(50))).scalars().all()
                for item in items:
                    print(item.id, item.file_name, item.char_count, "字符", "¥%.2f" % (item.quote_fen / 100), item.status)
            elif args.action == "show":
                item = await db.get(ExpertRequest, args.request_id)
                if item is None:
                    raise ValueError("申请不存在")
                print("申请：", item.id, "；未收款、未派单")
                print("文稿：", item.file_name, "；类型：", item.document_type)
                print("报价：¥%.2f" % (item.quote_fen / 100), "；字符数：", item.char_count)
                print("润色要求：", item.requirements)
                print("联系方式：", item.contact or "未填写")
    finally:
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "list", "show"])
    parser.add_argument("--request-id")
    args = parser.parse_args()
    if args.action == "show" and not args.request_id:
        parser.error("show 需要 --request-id")
    asyncio.run(run(args))
