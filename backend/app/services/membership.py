"""本地内测会员规则。无付款、无前端开通接口。所有时间以 UTC 保存。"""
from calendar import monthrange
from datetime import datetime, UTC
from fastapi import HTTPException
from backend.app.models.membership import Membership
from backend.app.models.user import User

FREE_CHAR_LIMIT = 2000
MONTHLY_PRICE_FEN = 990


def add_months(value: datetime, months: int) -> datetime:
    if not 1 <= months <= 120:
        raise ValueError("月份应在 1 至 120 之间")
    index = value.year * 12 + value.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return value.replace(year=year, month=month, day=min(value.day, monthrange(year, month)[1]))


async def membership_status(db, user_id: int) -> dict:
    user = await db.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=404, detail="内部测试用户不存在或不可用")
    row = await db.get(Membership, user_id)
    active = row is not None and row.expires_at > datetime.now(UTC).replace(tzinfo=None)
    return {
        "is_member": active,
        "expires_at": row.expires_at.isoformat() + "Z" if row else None,
        "char_limit": None if active else FREE_CHAR_LIMIT,
        "monthly_price_fen": MONTHLY_PRICE_FEN,
        "currency": "CNY", "payment_enabled": False,
        "mode": "local_internal_test", "auto_renew": False,
    }
