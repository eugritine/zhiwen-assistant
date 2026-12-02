
from datetime import datetime

from sqlalchemy import (
    String,
    DateTime,
    Integer,
    ForeignKey,
    func,
)
from sqlalchemy.dialects.mysql import BIGINT, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class ReviewReport(Base):

    __tablename__ = "review_reports"

    # 审查报告唯一编号
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
    )

    # 所属用户
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # 被审查的文档
    document_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("documents.id"),
        nullable=False,
        index=True,
    )

    # 审查类型：paper / contract
    review_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="paper",
        server_default="paper",
    )

    # 审查状态
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="completed",
        server_default="completed",
    )

    # 使用的模型名称
    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 完整 JSON 审查报告
    report_json: Mapped[str] = mapped_column(
        LONGTEXT,
        nullable=False,
    )

    # 输入 Token
    prompt_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        server_default="0",
    )

    # 输出 Token
    completion_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        server_default="0",
    )

    # 总 Token
    total_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        server_default="0",
    )

    # 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
    )

    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
