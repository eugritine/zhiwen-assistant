
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.user import User


router = APIRouter(
    prefix="/users",
    tags=["用户管理"],
)


# =====================================
# 1. 用户创建请求数据
# =====================================

class UserCreate(BaseModel):

    openid: str = Field(
        min_length=1,
        max_length=128,
        description="用户唯一标识",
    )

    nickname: str | None = Field(
        default=None,
        max_length=100,
        description="用户昵称",
    )


# =====================================
# 2. 创建用户
# =====================================

@router.post("/", status_code=201)
async def create_user(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
):

    # 检查用户是否已经存在
    result = await db.execute(
        select(User).where(
            User.openid == data.openid
        )
    )

    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="用户已经存在",
        )

    # 创建用户对象
    user = User(
        openid=data.openid,
        nickname=data.nickname,
    )

    try:
        db.add(user)
        await db.commit()
        await db.refresh(user)

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail="用户已存在或数据冲突",
        )

    return {
        "code": 0,
        "message": "用户创建成功",
        "data": {
            "id": user.id,
            "openid": user.openid,
            "nickname": user.nickname,
            "status": user.status,
        },
    }


# =====================================
# 3. 查询用户列表
# =====================================

@router.get("/")
async def get_users(
    db: AsyncSession = Depends(get_db),
):

    result = await db.execute(
        select(User).order_by(
            User.id.desc()
        ).limit(100)
    )

    users = result.scalars().all()

    return {
        "code": 0,
        "message": "success",
        "data": [
            {
                "id": user.id,
                "openid": user.openid,
                "nickname": user.nickname,
                "status": user.status,
            }
            for user in users
        ],
    }


# =====================================
# 4. 查询单个用户
# =====================================

@router.get("/{user_id}")
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):

    user = await db.get(
        User,
        user_id,
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="用户不存在",
        )

    return {
        "code": 0,
        "message": "success",
        "data": {
            "id": user.id,
            "openid": user.openid,
            "nickname": user.nickname,
            "status": user.status,
        },
    }
