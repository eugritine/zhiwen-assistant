from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models.expert import ExpertRequest
from backend.app.models.document import Document
from backend.app.api.v1.documents import UPLOAD_DIR
from backend.app.admin import auth

router = APIRouter(prefix='/admin', tags=['本地管理员后台'], dependencies=[Depends(auth.local_only)])
STATIC = Path(__file__).resolve().parent / 'static'
STATUS_LABELS = {'pending_review': '待确认', 'contacted': '已沟通', 'in_progress': '处理中', 'completed': '已完成', 'cancelled': '已取消'}


@router.get('')
@router.get('/')
async def dashboard(request: Request):
    try:
        auth.require_admin(request)
    except HTTPException:
        return RedirectResponse('/admin/login', status_code=303)
    return FileResponse(STATIC / 'index.html')


@router.get('/login')
async def login_page():
    token = auth.new_login_nonce()
    html = (STATIC / 'login.html').read_text().replace('{{LOGIN_NONCE}}', token)
    response = HTMLResponse(html)
    response.set_cookie(auth.LOGIN_COOKIE, token, max_age=300, httponly=True, samesite='strict', path='/admin')
    return response


@router.post('/login')
async def sign_in(request: Request):
    form = await request.form()
    auth.verify_login_nonce(request, str(form.get('_csrf', '')))
    auth.same_origin(request, allow_opaque=True)
    username = str(form.get('username', ''))[:100]
    password = str(form.get('password', ''))[:1000]
    try:
        token = auth.login(username, password, request.client.host)
    except HTTPException as error:
        if error.status_code in (401, 429):
            return RedirectResponse('/admin/login?error=' + ('rate' if error.status_code == 429 else 'credentials'), status_code=303)
        raise
    old = request.cookies.get(auth.COOKIE_NAME)
    if old:
        auth._sessions.pop(old, None)
    response = RedirectResponse('/admin', status_code=303)
    response.delete_cookie(auth.LOGIN_COOKIE, path='/admin')
    response.set_cookie(auth.COOKIE_NAME, token, max_age=auth.SESSION_SECONDS, httponly=True,
                        samesite='strict', secure=False, path='/admin')
    return response


@router.post('/logout', dependencies=[Depends(auth.require_write)])
async def sign_out(request: Request):
    auth.logout(request)
    response = JSONResponse({'ok': True})
    response.delete_cookie(auth.COOKIE_NAME, path='/admin')
    return response


@router.get('/assets/{filename}')
async def assets(filename: str):
    if filename not in ('admin.css', 'admin.js', 'login.js'):
        raise HTTPException(status_code=404)
    return FileResponse(STATIC / filename)


@router.get('/api/session')
async def session(session=Depends(auth.require_admin)):
    return {'username': session['username'], 'csrf': session['csrf']}


def summary(item):
    return {'id': item.id, 'user_id': item.user_id, 'document_id': item.document_id,
            'file_name': item.file_name, 'document_type': item.document_type,
            'char_count': item.char_count, 'price_fen': item.quote_fen,
            'contact': item.contact, 'status': item.status,
            'created_at': item.created_at.isoformat() + 'Z'}


@router.get('/api/requests', dependencies=[Depends(auth.require_admin)])
async def requests_list(status: str = '', page: int = Query(default=1, ge=1),
                        q: str = Query(default='', max_length=100), db: AsyncSession = Depends(get_db)):
    if status and status not in STATUS_LABELS:
        raise HTTPException(status_code=400, detail='状态筛选无效')
    filters = []
    if status:
        filters.append(ExpertRequest.status == status)
    if q.strip():
        term = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        filters.append(ExpertRequest.file_name.like(term, escape='\\') | ExpertRequest.contact.like(term, escape='\\') | ExpertRequest.id.like(term, escape='\\'))
    total = (await db.execute(select(func.count()).select_from(ExpertRequest).where(*filters))).scalar_one()
    items = (await db.execute(select(ExpertRequest).where(*filters).order_by(
        ExpertRequest.created_at.desc(), ExpertRequest.id.desc()).offset((page-1)*20).limit(20))).scalars().all()
    counts = dict((await db.execute(select(ExpertRequest.status, func.count()).group_by(ExpertRequest.status))).all())
    return {'items': [summary(item) for item in items], 'total': total, 'page': page, 'page_size': 20, 'counts': counts}


async def find_request(request_id, db):
    item = await db.get(ExpertRequest, request_id)
    if item is None:
        raise HTTPException(status_code=404, detail='申请不存在')
    return item


@router.get('/api/requests/{request_id}', dependencies=[Depends(auth.require_admin)])
async def detail(request_id: str, db: AsyncSession = Depends(get_db)):
    item = await find_request(request_id, db)
    document = await db.get(Document, item.document_id)
    original_available = False
    if document and document.user_id == item.user_id:
        path = (UPLOAD_DIR / document.storage_key).resolve()
        original_available = path.is_relative_to(UPLOAD_DIR.resolve()) and path.is_file()
    return {**summary(item), 'requirements': item.requirements, 'original_available': original_available,
            'payment_status': '未收款', 'dispatch_status': '未自动派单', 'source_chars': len(item.source_text)}


@router.get('/api/requests/{request_id}/text', dependencies=[Depends(auth.require_admin)])
async def source_text(request_id: str, offset: int = Query(default=0, ge=0),
                      limit: int = Query(default=6000, ge=1, le=12000), db: AsyncSession = Depends(get_db)):
    item = await find_request(request_id, db)
    return {'text': item.source_text[offset:offset+limit], 'offset': offset, 'total_chars': len(item.source_text)}


@router.get('/api/requests/{request_id}/source.txt', dependencies=[Depends(auth.require_admin)])
async def download_text(request_id: str, db: AsyncSession = Depends(get_db)):
    item = await find_request(request_id, db)
    return PlainTextResponse(item.source_text, headers={'Content-Disposition': 'attachment; filename="request-' + item.id + '.txt"'})


@router.get('/api/requests/{request_id}/original', dependencies=[Depends(auth.require_admin)])
async def download_original(request_id: str, db: AsyncSession = Depends(get_db)):
    item = await find_request(request_id, db)
    document = await db.get(Document, item.document_id)
    if document is None or document.user_id != item.user_id:
        raise HTTPException(status_code=404, detail='原始文件记录不存在')
    path = (UPLOAD_DIR / document.storage_key).resolve()
    if not path.is_relative_to(UPLOAD_DIR.resolve()) or not path.is_file():
        raise HTTPException(status_code=404, detail='原始文件已不存在，可下载申请保存的正文')
    return FileResponse(path, filename=item.file_name, media_type='application/octet-stream')


class StatusUpdate(BaseModel):
    status: Literal['pending_review', 'contacted', 'in_progress', 'completed', 'cancelled']


@router.patch('/api/requests/{request_id}', dependencies=[Depends(auth.require_write)])
async def update_status(request_id: str, body: StatusUpdate, db: AsyncSession = Depends(get_db)):
    item = await find_request(request_id, db)
    item.status = body.status
    await db.commit()
    return {'id': item.id, 'status': item.status}


@router.get('/api/style-jobs', dependencies=[Depends(auth.require_admin)])
async def style_jobs(db: AsyncSession = Depends(get_db)):
    from backend.app.models.membership import RewriteJob
    items = (await db.execute(select(RewriteJob).where(
        RewriteJob.status.in_(['needs_review', 'failed', 'interrupted'])).order_by(RewriteJob.created_at.desc()).limit(30))).scalars().all()
    return {'items': [{'id': item.id, 'file_name': item.file_name, 'status': item.status,
                        'document_type': item.document_type, 'error': item.error_message,
                        'processed_chunks': item.processed_chunks, 'total_chunks': item.total_chunks} for item in items]}


@router.get('/api/style-jobs/{job_id}', dependencies=[Depends(auth.require_admin)])
async def style_job_detail(job_id: str, segment: int = Query(default=0, ge=0), db: AsyncSession = Depends(get_db)):
    import json
    from backend.app.models.membership import RewriteJob
    item = await db.get(RewriteJob, job_id)
    if item is None or item.status not in ('needs_review', 'failed', 'interrupted'):
        raise HTTPException(status_code=404, detail='待人工处理任务不存在')
    results = json.loads(item.results_json)
    if not results:
        return {'id': item.id, 'file_name': item.file_name, 'error': item.error_message,
                'segment_count': 0, 'segment': 0, 'original': item.source_text[:6000], 'draft': '', 'evaluation': None}
    if segment >= len(results):
        raise HTTPException(status_code=400, detail='片段编号无效')
    result = results[segment]
    return {'id': item.id, 'file_name': item.file_name, 'error': item.error_message,
            'segment_count': len(results), 'segment': segment,
            'original': item.source_text[result.get('start_char', 0):result.get('end_char', 6000)],
            'draft': result['result'].get('rewritten_text', ''), 'evaluation': result.get('style_evaluation')}
