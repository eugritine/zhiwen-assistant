from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.services.membership import membership_status

router = APIRouter(prefix="/membership", tags=["本地内测会员"])


@router.get("/status")
async def get_membership_status(user_id: int, db: AsyncSession = Depends(get_db)):
    return {"code": 0, "message": "success", "data": await membership_status(db, user_id)}
