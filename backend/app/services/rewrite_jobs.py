import asyncio
import json
from datetime import datetime, UTC
from sqlalchemy import select, update
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.membership import RewriteJob
from backend.app.models.review_report import ReviewReport
from backend.app.services.style_gate import improve_with_style_gate, policy, is_delivery_eligible
from backend.app.services.text_chunker import chunk_text


def job_payload(job):
    return {"id": job.id, "document_id": job.document_id, "document_type": job.document_type,
            "status": job.status, "document_chars": job.document_chars,
            "submitted_chars": job.submitted_chars, "total_chunks": job.total_chunks,
            "processed_chunks": job.processed_chunks, "review_id": job.review_id,
            "error_message": job.error_message,
            "member_at_submission": bool(job.member_at_submission)}


async def interrupt_unfinished_jobs():
    # 本地单进程版本：进程重启后不重放模型请求，避免未知结果重复计费。
    async with AsyncSessionLocal() as db:
        ids = (await db.execute(select(RewriteJob.id).where(
            RewriteJob.status.in_(["queued", "running"])))).scalars().all()
    for job_id in ids:
        await finish_job(job_id, "服务重启，任务停止；已完成片段已保留，请核对记录后再操作")
        async with AsyncSessionLocal() as db:
            await db.execute(update(RewriteJob).where(RewriteJob.id == job_id).values(status="interrupted"))
            await db.commit()


async def finish_job(job_id, error=None, needs_review=False):
    async with AsyncSessionLocal() as db:
        job = await db.get(RewriteJob, job_id)
        if not job: return
        results = json.loads(job.results_json)
        deliverable = bool(results) and len(results) == job.total_chunks and all(is_delivery_eligible(item, job.source_text[item['start_char']:item['end_char']]) for item in results)
        if deliverable and not error and not needs_review and job.review_id is None:
            complete = len(results) == job.total_chunks and job.submitted_chars == job.document_chars
            usage = {key: sum(item["usage"][key] for item in results)
                     for key in ["prompt_tokens", "completion_tokens", "total_tokens"]}
            changes = [change for item in results for change in item["result"]["changes"]]
            notes = list(dict.fromkeys(note for item in results for note in item["result"]["notes"]))
            end = results[-1]["end_char"]
            rewritten_parts = []
            previous_end = 0
            for item in results:
                rewritten_parts.append(job.source_text[previous_end:item["start_char"]])
                rewritten_parts.append(item["result"]["rewritten_text"])
                previous_end = item["end_char"]
            if len(results) == job.total_chunks:
                rewritten_parts.append(job.source_text[previous_end:])
            report_data = {
                "task_type": "naturalize", "document_type": job.document_type,
                "document_id": job.document_id, "file_name": job.file_name,
                "status": "completed" if complete else "partial",
                "total_chunks": job.total_chunks, "reviewed_chunks": len(results),
                "document_chars": job.document_chars, "submitted_chars": job.submitted_chars,
                "original_text": job.source_text[:end],
                "rewritten_text": "".join(rewritten_parts),
                "changes": changes, "notes": notes,
                "coverage": "full" if complete else "partial", "job_id": job.id,
                "writing_references": results[0]["writing_references"],
                "style_evaluation": {**policy(), "passed": True,
                    "initial_max_score": max(item['style_evaluation']['initial_score'] for item in results),
                    "final_max_score": max(item['style_evaluation']['final_score'] for item in results),
                    "segment_count": len(results),
                    "initial_min_quality": min(item['style_evaluation']['initial_quality_score'] for item in results),
                    "final_min_quality": min(item['style_evaluation']['final_quality_score'] for item in results),
                    "rewrite_rounds_total": sum(item['style_evaluation']['rounds_used'] for item in results)},
            }
            report = ReviewReport(user_id=job.user_id, document_id=job.document_id,
                                  review_type="naturalize_" + job.document_type,
                                  status=report_data["status"], model_name=results[0]["usage"]["model"],
                                  report_json=json.dumps(report_data, ensure_ascii=False), **usage)
            db.add(report)
            await db.flush()
            job.review_id = report.id
        if not deliverable and not error:
            needs_review = True
            error = '模型风格自评未达交付目标，草稿仅保留在后台，请人工处理；这不是 AI 率检测结论'
        job.status = 'needs_review' if needs_review else ('failed' if error else 'completed')
        job.error_message = error
        job.updated_at = datetime.now(UTC).replace(tzinfo=None)
        await db.commit()


async def run_rewrite_job(job_id):
    async with AsyncSessionLocal() as db:
        job = (await db.execute(select(RewriteJob).where(RewriteJob.id == job_id).with_for_update())).scalar_one_or_none()
        if not job or job.status != "queued": return
        job.status = "running"
        job.updated_at = datetime.now(UTC).replace(tzinfo=None)
        source, kind = job.source_text, job.document_type
        await db.commit()
    chunks = chunk_text(source, max_chars=6000, overlap=0)
    try:
        for chunk in chunks:
            # 只有用户确认创建任务后才会执行本循环。
            generated = await improve_with_style_gate(chunk["content"], kind)
            generated['quality_passed'] = is_delivery_eligible(generated, chunk['content'])
            async with AsyncSessionLocal() as db:
                job = await db.get(RewriteJob, job_id)
                if not job or job.status != "running": return
                results = json.loads(job.results_json)
                results.append({"result": generated["result"], "usage": generated["usage"],
                                "start_char": chunk["start_char"], "end_char": chunk["end_char"],
                                "quality_passed": generated['quality_passed'],
                                "style_evaluation": generated['style_evaluation'], "writing_references": generated['writing_references']})
                job.results_json = json.dumps(results, ensure_ascii=False)
                job.processed_chunks = len(results)
                job.updated_at = datetime.now(UTC).replace(tzinfo=None)
                await db.commit()
            if not generated['quality_passed']:
                await finish_job(job_id, '达到轮次上限，表达质量或风格自评未满足交付条件；草稿未交付，请人工处理', needs_review=True)
                return
        await finish_job(job_id)
    except asyncio.CancelledError:
        # 已完成的分段结果已保存；未知的模型响应不自动重试。
        raise
    except Exception:
        await finish_job(job_id, "改写中断；草稿保留在后台且未交付。失败也可能产生模型费用，请先核对记录，勿直接重复提交")
