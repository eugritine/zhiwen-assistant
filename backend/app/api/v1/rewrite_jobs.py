import uuid
from datetime import datetime, UTC
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models.document import Document
from backend.app.models.membership import RewriteJob
from backend.app.models.user import User
from backend.app.services.membership import membership_status, FREE_CHAR_LIMIT
from backend.app.services.rewrite_jobs import job_payload, run_rewrite_job
from backend.app.services.text_chunker import chunk_text
from backend.app.services.style_gate import policy

router = APIRouter(prefix="/rewrite", tags=["内测长文改写"])


class JobRequest(BaseModel):
    document_type: Literal["paper", "contract", "proposal", "general"] = "general"
    quality_policy_version: Literal["reference-quality-v2"]
    confirmed_chars: int = Field(gt=0)
    request_key: str = Field(min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


async def document_plan(document_id, user_id, db):
    membership = await membership_status(db, user_id)
    document = (await db.execute(select(Document).where(
        Document.id == document_id, Document.user_id == user_id))).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在或无权访问")
    text = (document.extracted_text or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="文档没有可改写的正文")
    source = text if membership["is_member"] else text[:FREE_CHAR_LIMIT]
    return document, source, {**membership, "style_policy": policy(), "document_chars": len(text), "submitted_chars": len(source),
                             "total_chunks": len(chunk_text(source, max_chars=6000, overlap=0))}


@router.get("/documents/{document_id}/plan")
async def get_plan(document_id: int, user_id: int, db: AsyncSession = Depends(get_db)):
    _, _, plan = await document_plan(document_id, user_id, db)
    active = (await db.execute(select(RewriteJob).where(
        RewriteJob.user_id == user_id, RewriteJob.document_id == document_id,
        RewriteJob.status.in_(["queued", "running"])).order_by(RewriteJob.created_at.desc()).limit(1))).scalar_one_or_none()
    return {"code": 0, "message": "success", "data": {**plan, "active_job": job_payload(active) if active else None}}


@router.post("/documents/{document_id}/jobs", status_code=202)
async def create_job(document_id: int, request: JobRequest, background_tasks: BackgroundTasks,
                     user_id: int, db: AsyncSession = Depends(get_db)):
    # 同一用户同时只能有一个进行中的任务，重试按 request_key 查找原任务。
    user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="内部测试用户不存在")
    previous = (await db.execute(select(RewriteJob).where(
        RewriteJob.user_id == user_id, RewriteJob.request_key == request.request_key))).scalar_one_or_none()
    if previous:
        if previous.document_id != document_id or previous.document_type != request.document_type:
            raise HTTPException(status_code=409, detail="请求编号与原任务不一致")
        return {"code": 0, "message": "已有任务，不重复执行", "data": job_payload(previous)}
    active = (await db.execute(select(RewriteJob).where(
        RewriteJob.user_id == user_id, RewriteJob.status.in_(["queued", "running"])).limit(1))).scalar_one_or_none()
    if active:
        raise HTTPException(status_code=409, detail="已有改写任务正在执行，请先查看进度")
    document, source, plan = await document_plan(document_id, user_id, db)
    if request.confirmed_chars != plan["submitted_chars"]:
        raise HTTPException(status_code=409, detail="会员或字数规则发生变化，请刷新并重新确认处理范围")
    now = datetime.now(UTC).replace(tzinfo=None)
    job = RewriteJob(id=uuid.uuid4().hex, user_id=user_id, document_id=document_id,
                     request_key=request.request_key, document_type=request.document_type,
                     file_name=document.file_name, status="queued", source_text=source,
                     member_at_submission=int(plan["is_member"]), document_chars=plan["document_chars"],
                     submitted_chars=plan["submitted_chars"], total_chunks=plan["total_chunks"],
                     processed_chunks=0, results_json="[]", review_id=None,
                     error_message=None, created_at=now, updated_at=now)
    db.add(job)
    await db.commit()
    background_tasks.add_task(run_rewrite_job, job.id)
    return {"code": 0, "message": "改写任务已创建", "data": job_payload(job)}


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, user_id: int, db: AsyncSession = Depends(get_db)):
    job = (await db.execute(select(RewriteJob).where(
        RewriteJob.id == job_id, RewriteJob.user_id == user_id))).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"code": 0, "message": "success", "data": job_payload(job)}


@router.get("/job-requests/{request_key}")
async def find_job(request_key: str, user_id: int, db: AsyncSession = Depends(get_db)):
    job = (await db.execute(select(RewriteJob).where(
        RewriteJob.request_key == request_key, RewriteJob.user_id == user_id))).scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="尚未查到任务，请核对后端日志后再决定是否重新提交")
    return {"code": 0, "message": "success", "data": job_payload(job)}


@router.get("/results/{review_id}/text")
async def result_text(review_id: int, user_id: int, offset: int = 0, limit: int = 6000,
                      db: AsyncSession = Depends(get_db)):
    import json
    from backend.app.models.review_report import ReviewReport
    if offset < 0 or limit < 1 or limit > 12000:
        raise HTTPException(status_code=400, detail="分页参数无效")
    report = (await db.execute(select(ReviewReport).where(
        ReviewReport.id == review_id, ReviewReport.user_id == user_id))).scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="结果不存在")
    data = json.loads(report.report_json)
    if data.get("task_type") != "naturalize":
        raise HTTPException(status_code=400, detail="此记录不是自然化改写")
    text = data["rewritten_text"]
    return {"code": 0, "message": "success", "data": {
        "text": text[offset:offset+limit], "total_chars": len(text), "offset": offset,
        "next_offset": offset + limit if offset + limit < len(text) else None,
    }}
