
from datetime import datetime

from sqlalchemy import (
    String,
    DateTime,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class User(Base):

    __tablename__ = "users"

    # 用户唯一编号
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
    )

    # 微信用户唯一标识
    openid: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        nullable=False,
    )

    # 用户昵称
    nickname: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # 用户状态
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        server_default="active",
    )

    # 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
    )

    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

