
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(
    prefix="/rewrite",
    tags=["文本自然化"]
)


# 用户提交的数据格式
class RewriteRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=10000,
        description="需要优化的原始文本"
    )

    style: str = Field(
        default="academic",
        description="表达风格"
    )

    strength: str = Field(
        default="medium",
        description="改写强度"
    )


# 文本自然化接口
@router.post("/text")
async def rewrite_text(request: RewriteRequest):

    original_text = request.text.strip()

    if not original_text:
        return {
            "code": 400,
            "message": "文本不能为空",
            "data": None
        }

    # 当前使用 Mock 模式
    # 暂时不调用真实大模型

    return {
        "code": 0,
        "message": "请求成功，当前为模拟模式",
        "data": {
            "original_text": original_text,
            "rewritten_text": original_text,
            "style": request.style,
            "strength": request.strength,
            "mode": "mock",
            "is_mock": True,
            "notice": "这是模拟结果，尚未进行真实 AI 改写。"
        }
    }


# 文档自然化：用户确认后只处理指定的一个片段，不自动处理全文。
import json
from typing import Literal

from fastapi import Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.document import Document
from backend.app.models.review_report import ReviewReport
from backend.app.services.style_gate import improve_with_style_gate, is_delivery_eligible
from backend.app.services.text_chunker import chunk_text
from backend.app.services.membership import membership_status, FREE_CHAR_LIMIT


@router.post("/documents/{document_id}")
async def naturalize_document(
    document_id: int,
    user_id: int,
    document_type: Literal["paper", "contract", "proposal", "general"] = Query(default="general"),
    chunk_offset: int = Query(default=0, ge=0),
    quality_policy_version: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    if quality_policy_version != 'reference-quality-v2':
        raise HTTPException(status_code=409, detail='改写规则已升级，请刷新客户端并确认自评与复评流程后提交')
    result = await db.execute(select(Document).where(
        Document.id == document_id, Document.user_id == user_id,
    ))
    document = result.scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在或无权访问")
    membership = await membership_status(db, user_id)
    size = 6000 if membership['is_member'] else FREE_CHAR_LIMIT
    chunks = chunk_text(document.extracted_text or "", max_chars=size, overlap=0)
    if not chunks:
        raise HTTPException(status_code=422, detail="文档没有可改写的正文")
    if chunk_offset >= len(chunks):
        raise HTTPException(status_code=400, detail="片段编号超出文档范围")
    chunk = chunks[chunk_offset]
    try:
        generated = await improve_with_style_gate(chunk["content"], document_type)
    except Exception:
        raise HTTPException(status_code=502, detail="自然化改写失败，请检查模型配置或服务日志；可能已产生模型费用")
    if not is_delivery_eligible(generated, chunk['content']):
        raise HTTPException(status_code=409, detail='模型风格自评未达目标，未生成交付结果，请使用任务流程或人工处理')
    usage = generated["usage"]
    # completed 仅表示本文档全部片段已在本次覆盖；非首块也不误报全文完成。
    status = "completed" if len(chunks) == 1 else "partial"
    report_data = {
        "task_type": "naturalize", "document_type": document_type,
        "document_id": document.id, "file_name": document.file_name,
        "status": status, "total_chunks": len(chunks), "reviewed_chunks": 1,
        "chunk_offset": chunk_offset, "start_char": chunk["start_char"],
        "end_char": chunk["end_char"], "original_text": chunk["content"],
        **generated["result"],
        'writing_references': generated['writing_references'],
        'style_evaluation': {**generated['style_evaluation'], 'initial_max_score': generated['style_evaluation']['initial_score'],
                             'final_max_score': generated['style_evaluation']['final_score'], 'initial_min_quality': generated['style_evaluation']['initial_quality_score'], 'final_min_quality': generated['style_evaluation']['final_quality_score'], 'segment_count': 1},
    }
    report = ReviewReport(
        user_id=user_id, document_id=document.id,
        review_type="naturalize_" + document_type, status=status,
        model_name=usage["model"], report_json=json.dumps(report_data, ensure_ascii=False),
        prompt_tokens=usage["prompt_tokens"], completion_tokens=usage["completion_tokens"],
        total_tokens=usage["total_tokens"],
    )
    try:
        db.add(report)
        await db.commit()
        await db.refresh(report)
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=500, detail="改写结果保存失败，请检查记录与日志后再操作；可能已产生模型费用")
    return {"code": 0, "message": "片段自然化改写完成", "data": {
        "review_id": report.id, "document_id": document.id,
        "document_type": document_type, "status": status,
        "total_chunks": len(chunks), "reviewed_chunks": 1,
        "total_tokens": usage["total_tokens"], "report": report_data,
    }}
