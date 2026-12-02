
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

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[4]

# 上传文件保存目录
UPLOAD_DIR = PROJECT_ROOT / "backend" / "uploads"

# 最大文件大小：30MB
MAX_FILE_SIZE = 30 * 1024 * 1024

# 支持的文件格式
ALLOWED_TYPES = {
    ".pdf": "pdf",
    ".docx": "docx",
}


def validate_file(content: bytes, suffix: str):
    """检查文件真实格式。"""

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

    # 1. 检查文件扩展名
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="仅支持 PDF 和 DOCX 文件",
        )

    # 2. 检查用户是否存在
    user = await db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="用户不存在",
        )

    # 3. 读取文件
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

    # 4. 检查文件真实格式
    try:
        validate_file(content, suffix)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    # 5. 生成随机文件名
    storage_name = f"{uuid.uuid4().hex}{suffix}"

    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = UPLOAD_DIR / storage_name

    try:
        # 6. 保存原始文件
        file_path.write_bytes(content)

        # 7. 解析 PDF 或 Word
        parsed = parse_document(str(file_path))

        extracted_text = parsed["content"]

        if not extracted_text.strip():
            raise ValueError(
                "没有提取到正文，可能是扫描版文件，需要 OCR"
            )

        # 8. 生成文件 SHA256
        content_hash = hashlib.sha256(
            content
        ).hexdigest()

        # 9. 创建数据库记录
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

        # 10. 返回结果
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


# 查询当前用户的文档列表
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


# 查询文档正文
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
