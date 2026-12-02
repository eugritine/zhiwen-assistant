
from fastapi import APIRouter, HTTPException

from backend.app.core.database import check_database

router = APIRouter(
    prefix="/database",
    tags=["数据库管理"]
)


@router.get("/check")
async def database_check():
    try:
        version = await check_database()

        return {
            "code": 0,
            "message": "数据库连接成功",
            "data": {
                "database": "zhiwen",
                "mysql_version": version,
                "status": "connected"
            }
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="数据库连接失败，请检查配置"
        )
