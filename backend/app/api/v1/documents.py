import hashlib
import uuid
import zipfile

from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.document import Document
from backend.app.document.parser import parse_document


router = APIRouter(
    prefix="/documents",
    tags=["文档管理"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
UPLOAD_DIR = PROJECT_ROOT / "backend" / "uploads"
MAX_FILE_SIZE = 30 * 1024 * 1024
ALLOWED_TYPES = {
    ".pdf": "pdf",
    ".docx": "docx",
}


def validate_file(content: bytes, suffix: str):
    """检查 PDF 文件头或 DOCX 压缩包结构。"""

    if suffix == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ValueError("PDF 文件格式无效")

    elif suffix == ".docx":
        import io

        if not zipfile.is_zipfile(io.BytesIO(content)):
            raise ValueError("DOCX 文件格式无效")

        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())

            if "word/document.xml" not in names:
                raise ValueError("DOCX 文档结构无效")

            if len(names) > 10000:
                raise ValueError("DOCX 文件包含过多内部文件")


@router.post("/upload", status_code=201)
async def upload_document(
    user_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    original_name = Path(file.filename or "").name

    suffix = Path(original_name).suffix.lower()

    if suffix not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="仅支持 PDF 和 DOCX 文件",
        )

    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="用户不存在",
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="上传文件不能为空",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="文件不能超过30MB",
        )

    try:
        validate_file(content, suffix)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    storage_name = f"{uuid.uuid4().hex}{suffix}"

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = UPLOAD_DIR / storage_name

    try:
        file_path.write_bytes(content)

        parsed = parse_document(str(file_path))

        extracted_text = parsed["content"]

        if not extracted_text.strip():
            raise ValueError(
                "没有提取到正文，可能是扫描版文件，需要 OCR"
            )

        content_hash = hashlib.sha256(
            content
        ).hexdigest()

        document = Document(
            user_id=user_id,
            file_name=original_name,
            file_type=ALLOWED_TYPES[suffix],
            file_size=len(content),
            storage_key=storage_name,
            content_hash=content_hash,
            parse_status="completed",
            page_count=parsed.get("page_count"),
            word_count=len(extracted_text),
            extracted_text=extracted_text,
        )

        db.add(document)

        await db.commit()
        await db.refresh(document)

        return {
            "code": 0,
            "message": "文档上传和解析成功",
            "data": {
                "document_id": document.id,
                "file_name": document.file_name,
                "file_type": document.file_type,
                "file_size": document.file_size,
                "page_count": document.page_count,
                "word_count": document.word_count,
                "parse_status": document.parse_status,
                "content_preview": extracted_text[:500],
            },
        }

    except ValueError as error:
        await db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    except Exception:
        await db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="文档处理失败，请检查服务日志",
        )

    finally:
        await file.close()


@router.get("/")
async def list_documents(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document)
        .where(Document.user_id == user_id)
        .order_by(Document.id.desc())
        .limit(100)
    )

    documents = result.scalars().all()

    return {
        "code": 0,
        "message": "success",
        "data": [
            {
                "id": item.id,
                "file_name": item.file_name,
                "file_type": item.file_type,
                "file_size": item.file_size,
                "parse_status": item.parse_status,
                "page_count": item.page_count,
                "word_count": item.word_count,
            }
            for item in documents
        ],
    }


@router.get("/{document_id}/content")
async def get_document_content(
    document_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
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
            detail="文档不存在",
        )

    return {
        "code": 0,
        "message": "success",
        "data": {
            "document_id": document.id,
            "file_name": document.file_name,
            "content": document.extracted_text,
        },
    }
