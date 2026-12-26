from datetime import datetime
from sqlalchemy import String, DateTime, Integer, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.models.base import Base


class Membership(Base):
    __tablename__ = "memberships"
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), ForeignKey("users.id"), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RewriteJob(Base):
    __tablename__ = "rewrite_jobs"
    __table_args__ = (UniqueConstraint("user_id", "request_key", name="uq_rewrite_user_request"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), ForeignKey("users.id"), index=True)
    document_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), ForeignKey("documents.id"))
    request_key: Mapped[str] = mapped_column(String(64))
    document_type: Mapped[str] = mapped_column(String(20))
    file_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), index=True)
    source_text: Mapped[str] = mapped_column(LONGTEXT)
    # 以提交时的会员状态为准，任务执行期间到期不影响处理。
    member_at_submission: Mapped[int] = mapped_column(Integer)
    document_chars: Mapped[int] = mapped_column(Integer)
    submitted_chars: Mapped[int] = mapped_column(Integer)
    total_chunks: Mapped[int] = mapped_column(Integer)
    processed_chunks: Mapped[int] = mapped_column(Integer, default=0)
    results_json: Mapped[str] = mapped_column(LONGTEXT, default="[]")
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    review_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), ForeignKey("review_reports.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
