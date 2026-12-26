# 智文助手 · Zhiwen Assistant

智文助手是一款用于润色文稿的微信小程序，支持论文、合同、项目书和通用文稿。上传 PDF 后，选择文稿类型并确认处理范围，即可查看改写进度。完成后可以在历史记录中查看正文、修改对照和复核提示。

## 文稿处理

- 小程序支持上传 PDF，后端也支持 DOCX。单个文件最大 **30 MB**，原件存放在 `backend/uploads/`。
- 普通用户每次最多处理文稿开头的 **2,000 个字符**，会员可提交全文。后端将长文切成多个片段，每段最多 6,000 个字符。
- 后端通过 OpenAI Python SDK 调用 DeepSeek，按文稿类型提供[写作参考](backend/app/services/writing_references.py)。每段最多改写两轮，记录模型和 token 用量。
- 程序核对数字及其出现次数，模型检查改写是否保留原意，并对编辑质量和机械化程度打分。未通过[复核规则](backend/app/services/style_gate.py)的草稿留在管理后台供人工检查。风格分反映模型对措辞的主观评价。

会员由管理员在本机开通。真人润色支持报价和需求登记，尚未接入支付、自动续费或自动派单。

## 技术架构

```mermaid
flowchart TB
    MP[微信小程序] --> API[FastAPI 业务接口]
    ADMIN[本地管理后台] --> API
    API --> DOC[PDF / DOCX 解析]
    API --> JOB[进程内后台任务]
    JOB --> EDIT[表达优化与质量复评]
    EDIT --> MODEL[DeepSeek API]
    API --> DB[(MySQL)]
    JOB --> DB
    API --> FILES[本地文档存储]
```

[FastAPI 后端](backend/app/main.py)用 `BackgroundTasks` 在进程内执行[改写任务](backend/app/services/rewrite_jobs.py)，通过 SQLAlchemy 和 asyncmy 将进度及分段结果写入 MySQL。同一用户的请求按 `request_key` 去重。服务重启后，未完成的任务标为 `interrupted`，已保存的片段仍可在后台查看。

## 本地开发

在项目根目录执行下列命令。需要 Python 3.11 或更高版本、MySQL 和一个有权在开发库建表的账号。

### 安装依赖

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install fastapi 'uvicorn[standard]' sqlalchemy asyncmy python-dotenv openai pypdf python-docx python-multipart
```

### 配置环境变量

在项目根目录创建 `.env`，填写数据库密码、DeepSeek API 密钥和可用的模型名称。

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=zhiwen
DB_USER=zhiwen
DB_PASSWORD=填写本机数据库应用用户密码

AI_PROVIDER=deepseek
AI_API_KEY=填写你的服务端API密钥
AI_BASE_URL=https://api.deepseek.com
AI_MODEL=填写账号可用的模型名称
AI_TIMEOUT=120
```

### 初始化数据库

在 MySQL 中创建空的开发数据库，库名与 `DB_NAME` 一致。运行以下命令创建表。

```bash
python - <<'PY'
import asyncio
from backend.app.models import Base
from backend.app.core.database import engine

async def init():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await engine.dispose()

asyncio.run(init())
PY
```

### 启动后端

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

- [健康检查](http://127.0.0.1:8000/api/v1/health)
- [API 文档](http://127.0.0.1:8000/docs)
- [管理后台](http://127.0.0.1:8000/admin)仅限本机访问。在 `backend/.env.admin` 中单独设置 `ADMIN_USERNAME` 和 `ADMIN_PASSWORD_HASH`。

### 连接小程序

1. 在 API 文档中通过 `POST /api/v1/users/` 创建测试用户，把返回的 `data.id` 填入 [miniprogram/app.js](miniprogram/app.js) 的 `globalData.userId`。当前内测版使用固定用户 ID，尚未接入微信登录。
2. 用微信开发者工具导入 `miniprogram/`，设置自己的 AppID。在 [miniprogram/utils/config.js](miniprogram/utils/config.js) 中配置后端地址，同机调试可用默认值。
3. 选择一个带文本层的 PDF 试传。上传只解析文档，确认改写后才会把文稿片段发送给模型服务。

## 开发脚本

- [manage_membership.py](backend/manage_membership.py) 管理测试会员，[manage_expert.py](backend/manage_expert.py) 查询真人润色申请。
- [test_deepseek.py](backend/test_deepseek.py) 检查客户端配置。[test_deepseek_call.py](backend/test_deepseek_call.py) 和 [test_paper_review.py](backend/test_paper_review.py) 会调用模型，可能产生费用。部分测试脚本还会读取开发数据库。

`.env`、管理员配置、上传原件、报告、数据库备份和日志按 [.gitignore](.gitignore) 保留在本机。

## 后续计划

- 接入微信登录，完善服务端认证和用户数据访问控制。
- 锁定依赖版本，补充数据库迁移、自动化测试、部署、监控告警和备份恢复说明。
- 将长文任务移到独立进程，支持中断后恢复。
- 改进原文对照、结果导出、文稿管理和专家服务流程。
