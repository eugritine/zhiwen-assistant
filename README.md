<div align="center">

# 智文助手 · Zhiwen Assistant

### 少一点 AI 味，多一点你的表达。

面向论文、合同、项目书与日常文稿的智能表达优化工作台

**微信小程序 × FastAPI × DeepSeek**

[产品能力](#产品能力) · [使用流程](#使用流程) · [技术架构](#技术架构) · [本地开发](#本地开发) · [迭代方向](#迭代方向)

</div>

---

智文助手以**文本去 AI 化与自然表达优化**为核心，围绕文档上传、内容解析、分段改写、质量复评和结果回看，构建完整的文稿处理流程。

我们希望解决的，是文字中的模板化措辞、机械重复、空泛铺陈与生硬衔接，让内容更清晰、表达更具体，同时尽量保留作者原意、专业术语和个人语气。

## 产品能力

### 01 · 文稿去 AI 味

针对不同用途调整编辑策略，优先改善专业表达与可读性，再减少机械感和模板感。

| 文稿场景 | 优化重点 |
| --- | --- |
| 学术论文 | 优化学术表达与段落衔接，保留方法、证据、术语和引用 |
| 合同文本 | 整理生硬措辞，重点约束金额、期限、权利义务及条款含义 |
| 项目申报书 | 梳理目标、任务与交付表达，保留预算、指标和承诺边界 |
| 通用文稿 | 减少套话、重复与冗余修饰，提升表达的具体性和连贯性 |

输出包含**完整改写正文、重点修改对照与人工复核提示**，方便逐项核对，而不只是给出泛泛建议。

### 02 · 参考原则驱动的质量复评

将整理后的写作原则、原稿和候选稿一起纳入编辑流程：

- **先看质量**：检查专业性、结构、可读性及原意保留情况。
- **再看风格**：评估模板化、重复和生硬表达等现象。
- **保留数字**：对原稿与候选稿中的数字进行一致性检查。
- **有限迭代**：根据复评反馈继续优化，最多执行两轮改写。
- **交付门槛**：未满足质量与风格条件的候选稿不作为成功结果交付。

### 03 · 文档与长文任务

从文件到结果，尽量减少手工复制与反复操作。

- 后端支持 PDF、DOCX 文本解析，单文件上限为 30 MB；小程序当前围绕 PDF 上传组织交互。
- 长文按片段处理，记录任务状态、处理进度与已生成结果。
- 支持按任务与历史记录回看处理内容，并分段获取改写正文。
- 记录模型与 Token 使用量，便于追踪调用开销。
- 使用请求标识避免同一提交重复创建任务；服务重启时标记未完成任务。

### 04 · 用户端与运营工作台

| 模块 | 当前能力 |
| --- | --- |
| 微信小程序 | 文档上传、文稿类型选择、改写任务提交、进度查看与结果回看 |
| 会员体系 | 普通用户每次最多处理 2000 字符；有效会员按长文流程分段处理 |
| 专家润色 | 需求登记、报价展示与后台需求管理 |
| 管理后台 | 独立管理员登录、专家需求处理、改写任务查看 |

会员开通由本地管理流程控制；支付、自动续费与专家自动派单尚未启用。

## 使用流程

```mermaid
flowchart LR
    A[上传文稿] --> B[解析正文]
    B --> C[选择文稿类型]
    C --> D[确认处理范围]
    D --> E[分段改写与质量复评]
    E --> F[查看正文与修改对照]
    F --> G[人工复核与采用]
```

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

| 层级 | 技术与职责 |
| --- | --- |
| 用户界面 | 微信小程序原生框架：WXML、WXSS、JavaScript |
| 业务服务 | Python、FastAPI、Pydantic |
| 数据访问 | SQLAlchemy 异步会话、asyncmy、MySQL |
| 模型接入 | OpenAI Python SDK 接入 DeepSeek API |
| 文档解析 | pypdf、python-docx |
| 任务处理 | FastAPI BackgroundTasks 与数据库任务状态记录 |
| 管理界面 | FastAPI 路由与原生 HTML / CSS / JavaScript |

当前实现使用进程内后台任务，尚未接入 Redis / Celery 分布式任务队列。

## 项目结构

```text
zhiwen-assistant/
├── backend/
│   ├── app/
│   │   ├── admin/          # 管理员认证、后台接口与静态页面
│   │   ├── api/v1/         # 文档、改写、会员与专家需求接口
│   │   ├── core/           # 数据库配置与会话管理
│   │   ├── document/       # PDF / DOCX 文本解析
│   │   ├── models/         # 用户、文档、报告与任务数据模型
│   │   ├── services/       # 模型调用、表达优化与质量复评
│   │   └── main.py         # 后端应用入口
│   ├── manage_membership.py
│   ├── manage_expert.py
│   └── test_*.py           # 开发验证脚本，部分会访问数据库或模型
├── miniprogram/
│   ├── pages/              # 首页、上传、结果、历史、会员与专家页面
│   └── utils/              # 接口封装与后端地址配置
├── .gitignore
└── README.md
```

## 本地开发

开发环境需准备 Python、MySQL 数据库及对应应用用户。

### 1. 准备 Python 环境

使用 Python 3.11 或以上版本，在项目根目录执行：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install fastapi 'uvicorn[standard]' sqlalchemy asyncmy python-dotenv openai pypdf python-docx python-multipart
```

### 2. 配置环境变量

在项目根目录新建 `.env`，根据本机环境填写；下面仅为配置示意，不包含可用凭据。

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

模型名称由 `AI_MODEL` 配置，请使用自己的 DeepSeek 账号当前可用的模型。

### 3. 初始化开发数据库

在 MySQL 中准备好数据库与对应应用用户后，可对**新的空开发数据库**创建 ORM 数据表：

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

该步骤用于创建开发环境数据表。

### 4. 启动后端与小程序

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

- 健康检查：`http://127.0.0.1:8000/api/v1/health`
- API 文档：`http://127.0.0.1:8000/docs`
- 本地管理后台：`http://127.0.0.1:8000/admin`

使用微信开发者工具导入 `miniprogram/`，配置自己的 AppID，并在 `miniprogram/utils/config.js` 设置后端地址。当前 `app.js` 中的 `userId` 是内测占位值，需通过开发接口创建测试用户，并替换为对应用户 ID。

管理后台通过 `backend/.env.admin` 配置独立的管理员账号和密码哈希，使用本机地址访问。

## 数据与配置管理

本仓库发布应用源码与项目说明。以下内容由 `.gitignore` 排除，保留在本地：

- `.env`、管理员配置、API Key、数据库密码等敏感配置。
- 用户上传的 PDF / DOCX、合同文件和业务数据。
- 数据库文件、数据库导出、生成报告与备份。
- 日志、缓存、虚拟环境及第三方依赖目录。

模型服务通过环境变量配置，应用源码与运行配置分别管理。

## 迭代方向

- [ ] 完善微信登录、服务端认证和用户数据访问控制。
- [ ] 建立依赖锁定、数据库迁移与自动化验证流程。
- [ ] 引入独立任务执行与可恢复的长文处理机制。
- [ ] 完善原文与改写结果对照、结果导出和文稿管理体验。
- [ ] 推进专家服务流程、会员服务与运营后台建设。
- [ ] 补齐生产部署、监控告警与备份恢复文档。

---

<div align="center">

**让表达回到内容，让文字保留你的声音。**

</div>
