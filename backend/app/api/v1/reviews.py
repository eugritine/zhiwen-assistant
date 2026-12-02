
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Query

from backend.app.models.document import Document
from backend.app.models.review_report import ReviewReport

from backend.app.services.paper_structure import extract_sections
from backend.app.services.text_chunker import chunk_text
from backend.app.services.paper_review import review_paper_section
from backend.app.services.membership import membership_status, FREE_CHAR_LIMIT
from backend.app.core.database import get_db
from backend.app.models.review_report import ReviewReport


router = APIRouter(
    prefix="/reviews",
    tags=["论文审查报告"],
)


# =====================================
# 1. 查询历史审查报告列表
# =====================================

@router.get("/")
async def get_review_reports(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):

    result = await db.execute(
        select(ReviewReport)
        .where(ReviewReport.user_id == user_id)
        .order_by(ReviewReport.id.desc())
        .limit(100)
    )

    reports = result.scalars().all()

    return {
        "code": 0,
        "message": "success",
        "data": [
            {
                "id": item.id,
                "document_id": item.document_id,
                "review_type": item.review_type,
                "status": item.status,
                "model_name": item.model_name,
                "total_tokens": item.total_tokens,
                "created_at": (
                    item.created_at.isoformat()
                    if item.created_at else None
                ),
            }
            for item in reports
        ],
    }


# =====================================
# 2. 查询单份完整审查报告
# =====================================

@router.get("/{review_id}")
async def get_review_report(
    review_id: int,
    user_id: int,
    preview_chars: int | None = Query(default=None, ge=1, le=12000),
    db: AsyncSession = Depends(get_db),
):

    result = await db.execute(
        select(ReviewReport).where(
            ReviewReport.id == review_id,
            ReviewReport.user_id == user_id,
        )
    )

    report = result.scalar_one_or_none()

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="审查报告不存在",
        )

    try:
        report_data = json.loads(report.report_json)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="审查报告数据格式错误",
        )

    if isinstance(preview_chars, int) and report_data.get("task_type") == "naturalize":
        rewritten = report_data.get("rewritten_text", "")
        report_data["rewritten_total_chars"] = len(rewritten)
        report_data["rewritten_text"] = rewritten[:preview_chars]
        report_data["original_text"] = report_data.get("original_text", "")[:preview_chars]
        report_data["changes"] = report_data.get("changes", [])[:20]
        report_data["notes"] = report_data.get("notes", [])[:20]

    return {
        "code": 0,
        "message": "success",
        "data": {
            "id": report.id,
            "user_id": report.user_id,
            "document_id": report.document_id,
            "review_type": report.review_type,
            "status": report.status,
            "model_name": report.model_name,
            "report": report_data,
            "usage": {
                "prompt_tokens": report.prompt_tokens,
                "completion_tokens": report.completion_tokens,
                "total_tokens": report.total_tokens,
            },
            "created_at": (
                report.created_at.isoformat()
                if report.created_at else None
            ),
        },
    }

# =====================================
# 3. 按章节执行 AI 论文审查
# =====================================

@router.post("/paper/{document_id}")
async def review_document_section(
    document_id: int,
    user_id: int,
    section_name: str = Query(
        default="introduction",
        description="章节名称，例如 introduction、method、experiments",
    ),
    max_chunks: int = Query(
        default=1,
        ge=1,
        le=5,
        description="本次最多审查的文本块数量",
    ),
    chunk_offset: int = Query(
        default=0,
        ge=0,
        description="从第几个文本块开始审查",
),
    db: AsyncSession = Depends(get_db),
):
    """
    对指定论文的指定章节进行 AI 审查。

    默认只审查一个文本块，避免一次请求产生过多费用。
    """

    raise HTTPException(status_code=410, detail='旧章节审查入口已停用，请使用带自评与复评的文稿改写流程')

    allowed_sections = {
        "abstract",
        "introduction",
        "related_work",
        "method",
        "experiments",
        "discussion",
        "conclusion",
    }

    if section_name not in allowed_sections:
        raise HTTPException(
            status_code=400,
            detail="不支持的章节名称",
        )

    # 1. 检查用户是否拥有该文档
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == user_id,
        )
    )

    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="文档不存在或无权访问",
        )

    paper_text = document.extracted_text or ""

    if not paper_text.strip():
        raise HTTPException(
            status_code=422,
            detail="文档没有可审查的正文",
        )

    # 2. 识别论文结构
    structure = extract_sections(paper_text)

    matched_sections = [
        item
        for item in structure["sections"]
        if item["section_name"] == section_name
    ]

    if not matched_sections:
        raise HTTPException(
            status_code=404,
            detail=f"没有识别到 {section_name} 章节",
        )

    # 多个同名章节时，先审查第一个
    section = matched_sections[0]

    section_content = section["content"]

    membership = await membership_status(db, user_id)
    if not membership["is_member"] and max_chunks != 1:
        raise HTTPException(status_code=403, detail="普通用户每次最多处理 2000 字符")

    # 3. 对章节内容进行分块
    chunks = chunk_text(
        text=section_content,
        max_chars=6000 if membership["is_member"] else FREE_CHAR_LIMIT,
        overlap=500,
    )

    if not chunks:
        raise HTTPException(
            status_code=422,
            detail="章节内容为空",
        )

    selected_chunks = chunks[
        chunk_offset:chunk_offset + max_chunks
    ]
    reports = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0
    failure = None

    # 4. 逐块调用 DeepSeek
    for chunk in selected_chunks:

        try:
            ai_result = await review_paper_section(
                section_name=section_name,
                section_content=chunk["content"],
            )

            reports.append({
                "chunk_index": chunk["chunk_index"],
                "start_char": chunk["start_char"],
                "end_char": chunk["end_char"],
                "review": ai_result["review"],
                "usage": ai_result["usage"],
            })

            total_prompt_tokens += (
                ai_result["usage"]["prompt_tokens"]
            )

            total_completion_tokens += (
                ai_result["usage"]["completion_tokens"]
            )

            total_tokens += (
                ai_result["usage"]["total_tokens"]
            )

        except Exception as error:
            # 保留已经成功审查的块
            failure = type(error).__name__
            break

    if not reports:
        raise HTTPException(
            status_code=502,
            detail="AI 审查失败，请检查模型配置或服务日志",
        )

    # 5. 判断任务状态
    is_complete = (
        failure is None
        and chunk_offset + len(selected_chunks) >= len(chunks)
    )
    status = "completed" if is_complete else "partial"

    # 6. 构建审查报告
    report_data = {
        "document_id": document_id,
        "file_name": document.file_name,
        "section_name": section_name,
        "status": status,
        "total_chunks": len(chunks),
        "reviewed_chunks": len(reports),
        "failed_reason": failure,
        "reviews": reports,
        "chunk_offset": chunk_offset,
    }

    # 7. 保存到 MySQL
    report = ReviewReport(
        user_id=user_id,
        document_id=document_id,
        review_type=f"paper_{section_name}",
        status=status,
        model_name=reports[0]["usage"]["model"],
        report_json=json.dumps(
            report_data,
            ensure_ascii=False,
        ),
        prompt_tokens=total_prompt_tokens,
        completion_tokens=total_completion_tokens,
        total_tokens=total_tokens,
    )

    try:
        db.add(report)
        await db.commit()
        await db.refresh(report)

    except Exception:
        await db.rollback()
        raise

    # 8. 返回结果
    return {
        "code": 0,
        "message": "章节审查完成" if is_complete else "章节审查部分完成",
        "data": {
            "review_id": report.id,
            "document_id": document_id,
            "section_name": section_name,
            "status": status,
            "total_chunks": len(chunks),
            "reviewed_chunks": len(reports),
            "total_tokens": total_tokens,
            "report": report_data,
        },
    }
