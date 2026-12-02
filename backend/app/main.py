
from pathlib import Path
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from backend.app.core.database import close_database

from backend.app.api.v1.rewrite import router as rewrite_router
from backend.app.api.v1.rewrite_jobs import router as rewrite_jobs_router
from backend.app.api.v1.membership import router as membership_router
from backend.app.api.v1.expert import router as expert_router
from backend.app.admin.router import router as admin_router
from backend.app.services.rewrite_jobs import interrupt_unfinished_jobs
from backend.app.api.v1.database import router as database_router
from backend.app.api.v1.users import router as users_router
from backend.app.api.v1.documents import router as documents_router
from backend.app.api.v1.reviews import router as reviews_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await interrupt_unfinished_jobs()
    yield
    await close_database()


app = FastAPI(
    title="智文助手",
    description="AI 文本自然化、论文审查和合同审查系统",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
async def home():
    return {
        "message": "欢迎使用智文助手！",
        "status": "running",
        "version": "1.0.0",
    }


@app.get("/api/v1/health")
async def health():
    return {
        "code": 0,
        "message": "success",
        "data": {
            "api": "ok",
        },
    }


# 注册业务路由
app.include_router(rewrite_router, prefix="/api/v1")
app.include_router(database_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(reviews_router, prefix="/api/v1")

app.include_router(rewrite_jobs_router, prefix="/api/v1")
app.include_router(membership_router, prefix="/api/v1")

app.include_router(expert_router, prefix="/api/v1")

app.include_router(admin_router)


@app.middleware("http")
async def admin_response_headers(request, call_next):
    response = await call_next(request)
    if request.url.path == "/admin" or request.url.path.startswith("/admin/"):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response
