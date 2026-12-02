from datetime import datetime
from sqlalchemy import String, DateTime, Integer, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.models.base import Base


class ExpertRequest(Base):
    __tablename__ = "expert_requests"
    __table_args__ = (UniqueConstraint("user_id", "request_key", name="uq_expert_user_request"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), ForeignKey("users.id"), index=True)
    document_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), ForeignKey("documents.id"))
    request_key: Mapped[str] = mapped_column(String(64))
    file_name: Mapped[str] = mapped_column(String(255))
    document_type: Mapped[str] = mapped_column(String(20))
    char_count: Mapped[int] = mapped_column(Integer)
    quote_fen: Mapped[int] = mapped_column(Integer)
    source_text: Mapped[str] = mapped_column(LONGTEXT)
    requirements: Mapped[str] = mapped_column(String(2000))
    contact: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="pending_review")
    created_at: Mapped[datetime] = mapped_column(DateTime)
