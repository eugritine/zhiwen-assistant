"""仅限本机操作；不提供可由小程序调用的会员开通接口。"""
import argparse
import asyncio
from datetime import datetime, UTC
from sqlalchemy import select
from backend.app.core.database import AsyncSessionLocal, close_database, engine
from backend.app.models import Base
from backend.app.models.user import User
from backend.app.models.membership import Membership, RewriteJob
from backend.app.services.membership import add_months, membership_status


async def run(args):
    try:
        if args.action == "init":
            async with engine.begin() as connection:
                await connection.run_sync(lambda sync: Base.metadata.create_all(
                    sync, tables=[Membership.__table__, RewriteJob.__table__], checkfirst=True))
            print("内测会员和改写任务表已就绪，未修改已有用户/文档/报告表")
            return
        async with AsyncSessionLocal() as db:
            user = (await db.execute(select(User).where(User.id == args.user_id).with_for_update())).scalar_one_or_none()
            if user is None:
                raise ValueError("测试用户不存在，不会自动创建用户")
            row = await db.get(Membership, args.user_id)
            if args.action == "grant":
                now = datetime.now(UTC).replace(tzinfo=None)
                start = max(now, row.expires_at) if row else now
                expires = add_months(start, args.months)
                if row: row.expires_at = expires
                else: db.add(Membership(user_id=args.user_id, expires_at=expires))
                await db.commit()
                print("已为内部测试用户开通/续期；未发生收款。到期 UTC：", expires.isoformat())
            elif args.action == "revoke":
                if row:
                    row.expires_at = datetime.now(UTC).replace(tzinfo=None)
                    await db.commit()
                print("内部测试会员已到期，未删除历史记录")
            else:
                status = await membership_status(db, args.user_id)
                print("有效会员：", status["is_member"], "；到期时间：", status["expires_at"])
    finally:
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "status", "grant", "revoke"])
    parser.add_argument("--user-id", type=int, default=1)
    parser.add_argument("--months", type=int, default=1)
    args = parser.parse_args()
    asyncio.run(run(args))
