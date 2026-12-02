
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


class Document(Base):
    __tablename__ = "documents"

    # 文档唯一编号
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

    # 原始文件名称
    file_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # 文件类型
    file_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # 文件大小
    file_size: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
    )

    # 文件存储路径
    storage_key: Mapped[str] = mapped_column(
        String(500),
        unique=True,
        nullable=False,
    )

    # 文件 SHA256
    content_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # 解析状态
    parse_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    # PDF 页数
    page_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # 文本长度
    word_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        default=0,
        server_default="0",
    )

    # 提取的完整正文
    extracted_text: Mapped[str | None] = mapped_column(
        LONGTEXT,
        nullable=True,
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

