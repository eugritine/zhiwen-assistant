
import os
from pathlib import Path
from typing import AsyncGenerator

from dotenv import load_dotenv

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# =====================================
# 1. 加载项目根目录的 .env 文件
# =====================================

PROJECT_ROOT = Path(__file__).resolve().parents[3]

load_dotenv(PROJECT_ROOT / ".env", override=False)


# =====================================
# 2. 读取数据库配置
# =====================================

DB_USER = os.getenv("DB_USER", "zhiwen")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "zhiwen")


if not DB_PASSWORD:
    raise RuntimeError(
        "没有配置 DB_PASSWORD，请检查项目根目录 .env 文件"
    )


# =====================================
# 3. 创建数据库连接地址
# =====================================

DATABASE_URL = URL.create(
    drivername="mysql+asyncmy",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
    query={
        "charset": "utf8mb4"
    }
)


# =====================================
# 4. 创建异步数据库引擎
# =====================================

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_recycle=1800,
    connect_args={
        "connect_timeout": 10
    }
)


# =====================================
# 5. 创建数据库 Session 工厂
# =====================================

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


# =====================================
# 6. 提供数据库 Session
# =====================================

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


# =====================================
# 7. 检查数据库连接
# =====================================

async def check_database() -> str:

    async with engine.connect() as connection:

        result = await connection.execute(
            text("SELECT VERSION()")
        )

        version = result.scalar_one()

        return version


# =====================================
# 8. 关闭数据库连接
# =====================================

async def close_database():

    await engine.dispose()

