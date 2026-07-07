# ISS-001 Bootstrap Decision：初始化项目工程与基础约束

## 1. Issue 信息

- Issue ID：`ISS-001`
- 标题：初始化项目工程与基础约束
- 类型：Engineering bootstrap
- 来源：
  - `docs/base/Issues.md`
  - `docs/base/Architecture.md`
  - `docs/base/ModuleRequirements.md`
  - `docs/base/TechSelection.md`

## 2. 决策目标

建立前后端工程基础，使后续 `users`、`schools`、`jobs`、`recommendations`、`tasks` 等模块可以在统一目录、统一命令和统一环境变量约束下继续开发。

本 issue 只解决工程初始化和基础约束，不实现业务数据模型、数据库迁移、推荐逻辑、采集任务或正式鉴权。

## 3. Repository 结构

建议采用前后端分目录的模块化单体结构：

```text
frontend/
  app/
  package.json
  tsconfig.json
  next.config.ts
  .env.example

backend/
  app/
    main.py
    core/
      config.py
    users/
    schools/
    jobs/
    recommendations/
    tasks/
  tests/
  pyproject.toml
  .env.example

README.md
```

根目录保持产品文档与跨端说明。`frontend/` 和 `backend/` 各自维护依赖、lint、test、typecheck 命令，避免一开始引入复杂 monorepo 工具。

## 4. Frontend placement

前端放在 `frontend/`，使用：

- `Next.js`
- `TypeScript`
- `ESLint`
- 先使用 Next.js 默认样式或最小 CSS；`Tailwind CSS` 和 `shadcn/ui` 可在后续 UI issue 中引入

首屏只提供基础页面，用于验证工程可以启动，例如显示项目名、后端健康检查入口说明或静态状态信息。

建议基础命令：

```text
npm run dev
npm run lint
npm run test
npm run typecheck
```

若初始阶段未引入完整测试框架，`npm run test` 也必须存在，并执行一个最小可通过的 smoke test 或占位测试脚本，避免后续 CI 命令缺失。

## 5. Backend placement

后端放在 `backend/`，使用：

- `FastAPI`
- `Python`
- `Pydantic Settings` 或等价方式管理配置
- `pytest`
- `ruff`
- `mypy` 或等价类型检查入口

后端推荐最小结构：

```text
backend/app/
  main.py
  core/
    config.py
  users/
  schools/
  jobs/
  recommendations/
  tasks/
```

`users`、`schools`、`jobs`、`recommendations`、`tasks` 在 ISS-001 中只作为模块边界预留，可包含 `__init__.py`，不实现业务逻辑。

后端必须提供健康检查接口：

```text
GET /health
```

建议返回：

```json
{
  "status": "ok",
  "service": "jobmatch-backend"
}
```

## 6. Package and dependency management choices

### Frontend

使用 `npm` 管理依赖。理由：

1. Next.js 官方默认支持清晰。
2. 当前仓库没有既有前端包管理约束。
3. 降低 ISS-001 的初始化复杂度。

### Backend

使用 `pyproject.toml` 记录 Python 依赖与工具配置。推荐优先使用标准 `venv + pip` 启动路径，避免在首个 issue 中强绑定更重的 Python 包管理器。

后续如需要统一锁文件和环境复现，可单独评估 `uv` 或 `poetry`。

## 7. Environment variables

前后端分别提供 `.env.example`，实际 `.env` 不提交。

### Frontend reserved variables

```text
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

### Backend required and reserved variables

```text
APP_ENV=local
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/jobmatch
REDIS_URL=redis://localhost:6379/0
OPENAI_API_KEY=
```

ISS-001 只预留 PostgreSQL、Redis、OpenAI API 配置项，不连接真实服务。

环境变量缺失时必须有清晰错误提示。建议规则：

1. `APP_ENV` 必填。
2. `DATABASE_URL`、`REDIS_URL`、`OPENAI_API_KEY` 在 `local` 环境允许为空或使用占位值，但配置层必须能说明它们是预留项。
3. 在非 `local` 环境中，关键外部服务变量缺失应启动失败，并提示缺失变量名。

## 8. Local development commands

建议在 `README.md` 中记录最小启动路径。

前端：

```text
cd frontend
npm install
npm run dev
```

后端：

```text
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
uvicorn app.main:app --reload
```

后端健康检查：

```text
curl http://localhost:8000/health
```

## 9. Health checks

ISS-001 只实现应用级健康检查：

- `GET /health`
- 不检查 PostgreSQL
- 不检查 Redis
- 不检查 OpenAI API

数据库、队列、AI 服务连通性检查应放到后续基础设施或观测 issue 中，避免 ISS-001 依赖外部服务才能验收。

## 10. Lint, format, test commands

### Frontend

```text
npm run lint
npm run test
npm run typecheck
```

建议：

- `lint`：Next.js ESLint
- `typecheck`：`tsc --noEmit`
- `test`：最小 smoke test 或后续测试框架入口

### Backend

```text
ruff check .
ruff format --check .
pytest
mypy app
```

也可以封装为：

```text
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

## 11. Non-goals

ISS-001 不做以下内容：

1. 不建立业务数据库表。
2. 不创建 Alembic migration。
3. 不实现用户、学校、职位、推荐、任务等业务 API。
4. 不连接 PostgreSQL、Redis 或 OpenAI API。
5. 不实现登录、权限或角色控制。
6. 不引入采集、解析、推荐、提醒等异步任务逻辑。
7. 不引入复杂部署、Docker Compose 或 CI，除非用户单独批准。

## 12. Verification path

完成实现后，至少验证：

1. `frontend/` 可以本地启动并显示基础页面。
2. `backend/` 可以本地启动。
3. `GET /health` 返回 `status: ok`。
4. 前端 `lint`、`test`、`typecheck` 命令存在并可运行。
5. 后端 `ruff`、`pytest`、`mypy` 命令存在并可运行。
6. `.env.example` 包含 PostgreSQL、Redis、OpenAI API 预留配置。
7. 缺少必要环境变量时，错误信息明确指出缺失变量名。

## 13. Remaining risks

1. Next.js 初始化可能需要联网安装依赖；如当前环境无法联网，需要改为手写最小工程文件或等待依赖安装权限。
2. Python 依赖安装可能受本地 Python 版本影响；实现前需检查当前 Python 版本。
3. 如果后续要求 Docker Compose 或 CI，本决策需要扩展，但不应阻塞 ISS-001 的最小验收。

## 14. Recommended next step

请审批本 Bootstrap decision。审批后进入代码实现阶段，按本文档创建 `frontend/`、`backend/`、`.env.example`、基础命令、健康检查与最小测试。
