import uuid
from datetime import datetime, UTC
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models.document import Document
from backend.app.models.expert import ExpertRequest
from backend.app.models.user import User
from backend.app.services.expert import quote_for_chars

router = APIRouter(prefix="/expert", tags=["真人专家润色内测"])


def public_request(item):
    return {"id": item.id, "document_id": item.document_id, "file_name": item.file_name,
            "document_type": item.document_type, "char_count": item.char_count,
            "price_fen": item.quote_fen, "currency": "CNY", "status": item.status,
            "payment_status": "not_collected", "dispatch_status": "not_dispatched",
            "created_at": item.created_at.isoformat() + "Z",
            "message": "需求已登记，待人工确认；当前未收款、未派单"}


async def user_document(db, user_id, document_id):
    user = await db.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=404, detail="内部测试用户不存在或不可用")
    document = (await db.execute(select(Document).where(
        Document.id == document_id, Document.user_id == user_id))).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="文稿不存在或无权访问")
    text = (document.extracted_text or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="文稿没有可报价的正文")
    return document, text


@router.get("/documents/{document_id}/quote")
async def document_quote(document_id: int, user_id: int, db: AsyncSession = Depends(get_db)):
    document, text = await user_document(db, user_id, document_id)
    return {"code": 0, "message": "success", "data": {
        "document_id": document.id, "file_name": document.file_name, **quote_for_chars(len(text))}}


class ExpertRequestBody(BaseModel):
    document_id: int = Field(gt=0)
    document_type: Literal["paper", "contract", "proposal", "general"] = "general"
    requirements: str = Field(default="", max_length=2000)
    contact: str = Field(default="", max_length=100)
    confirmed_chars: int = Field(gt=0)
    confirmed_price_fen: int = Field(gt=0)
    request_key: str = Field(min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


@router.post("/requests", status_code=201)
async def create_request(body: ExpertRequestBody, user_id: int, db: AsyncSession = Depends(get_db)):
    # 锁定本地测试用户以串行处理重复提交；不接受前端传来的会员/已付款状态。
    user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None or user.status != "active":
        raise HTTPException(status_code=404, detail="内部测试用户不存在或不可用")
    old = (await db.execute(select(ExpertRequest).where(
        ExpertRequest.user_id == user_id, ExpertRequest.request_key == body.request_key))).scalar_one_or_none()
    if old:
        if (old.document_id, old.document_type, old.char_count, old.quote_fen, old.requirements, old.contact) != (
                body.document_id, body.document_type, body.confirmed_chars, body.confirmed_price_fen,
                body.requirements.strip(), body.contact.strip()):
            raise HTTPException(status_code=409, detail="请求编号已用于另一份申请，请查询原申请")
        return {"code": 0, "message": "已登记，不重复创建", "data": public_request(old)}
    document, text = await user_document(db, user_id, body.document_id)
    quote = quote_for_chars(len(text))
    if body.confirmed_chars != len(text) or body.confirmed_price_fen != quote["price_fen"]:
        raise HTTPException(status_code=409, detail="文稿或报价发生变化，请重新获取报价并确认")
    item = ExpertRequest(id=uuid.uuid4().hex, user_id=user_id, document_id=document.id,
                         request_key=body.request_key, file_name=document.file_name,
                         document_type=body.document_type, char_count=len(text), quote_fen=quote["price_fen"],
                         source_text=text, requirements=body.requirements.strip(), contact=body.contact.strip(),
                         status="pending_review", created_at=datetime.now(UTC).replace(tzinfo=None))
    db.add(item)
    await db.commit()
    return {"code": 0, "message": "需求已登记，未扣款", "data": public_request(item)}


@router.get("/requests/by-key/{request_key}")
async def find_request(request_key: str, user_id: int, db: AsyncSession = Depends(get_db)):
    item = (await db.execute(select(ExpertRequest).where(
        ExpertRequest.request_key == request_key, ExpertRequest.user_id == user_id))).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="暂未查到申请，可稍后再次查询")
    return {"code": 0, "message": "success", "data": public_request(item)}
