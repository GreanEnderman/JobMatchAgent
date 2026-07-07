# ISS-002 Issue Brief：建立基础数据模型与数据库迁移

## 1. Issue 信息

- Issue ID：`ISS-002`
- 标题：建立基础数据模型与数据库迁移
- 类型：Data Model / Foundation Model
- 优先级：P0
- MVP 阶段：MVP 1
- 依赖：`ISS-001`

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/TechSelection.md`
- `docs/issue-workflow/02-technical-designs/ISS-001-bootstrap-decision.md`

## 3. 问题陈述

当前系统已经在 `ISS-001` 中明确了前后端工程、`FastAPI + Python` 后端、`PostgreSQL` 数据库预留和基础模块边界，但还没有可迁移、可追溯、可被后续业务模块复用的核心数据模型。

`ISS-002` 需要建立首期信息系统的数据底座，让用户、学校、公司、职位来源、原始职位、标准职位、学生求职偏好、学生画像、推荐结果、学生反馈和站内提醒具备结构化存储能力。该 issue 不直接实现业务 API、采集任务、推荐算法或前端页面，而是为后续 `ISS-003` 到 `ISS-029` 提供稳定 schema 基础。

## 4. 系统价值

1. 为职位库、学生画像、推荐结果和反馈闭环提供统一数据基础。
2. 保证原始职位与标准职位分表存储，并保留来源链路，支持后续清洗、去重、审计和排错。
3. 为单一学校试点预留多学校扩展能力，避免后续用户和企业定向模型重构。
4. 通过迁移工具管理 schema 变更，使空库初始化、环境重建和后续迭代可重复执行。
5. 为后续推荐可解释性、站内提醒和行为反馈提供可追溯外键关系。

## 5. 范围内

本 issue 覆盖以下核心表或等价模型：

1. `User`、`School`、`StudentAccount`、`EnterpriseAccount`。
2. `Company`。
3. `JobSource`。
4. `RawJob`。
5. `Job` 或 `NormalizedJob` 作为标准职位主表。
6. `StudentPreference` 或 `PreferenceProfile`。
7. `StudentProfile`。
8. `Recommendation`。
9. `JobFeedback`。
10. `Notification`。

本 issue 还应覆盖：

1. 数据库迁移工具初始化与首个 schema migration。
2. SQLAlchemy 或 SQLModel ORM 基础模型。
3. 所有核心表统一包含 `id`、`created_at`、`updated_at`。
4. 关键状态字段使用枚举或受控字符串。
5. 职位、学生画像、推荐结果、反馈、提醒之间的可追溯关系。
6. 原始职位、标准职位、职位来源之间的可追溯关系。

## 6. 范围外

1. 不实现正式登录、鉴权、会话或权限中间件。
2. 不实现用户、职位、推荐、提醒等业务 CRUD API。
3. 不实现职位采集、JD 解析、清洗、去重或状态维护任务。
4. 不实现推荐候选筛选、排序、解释生成或重算任务。
5. 不引入独立向量数据库；`pgvector` 如需预留，应只作为兼容性设计，不阻塞首个迁移。
6. 不实现前端页面。
7. 不实现生产部署、Docker Compose 或 CI，除非后续 issue 单独批准。

## 7. 依赖与前置条件

1. `ISS-001` 已确定后端位于 `backend/`，使用 `FastAPI + Python`。
2. `ISS-001` 已预留 `DATABASE_URL=postgresql://postgres:postgres@localhost:5432/jobmatch`。
3. 后端应继续使用 `pyproject.toml` 管理依赖和工具配置。
4. 本 issue 可选择 `SQLAlchemy` 或 `SQLModel`，但应贴合当前后端项目实际依赖和代码风格。
5. 需要使用迁移工具管理 schema，优先选择 Python/FastAPI 生态常用方案，例如 `Alembic`。

## 8. 验收标准

1. 数据库迁移可从空库执行成功。
2. 核心表均可创建。
3. 所有核心表包含 `id`、`created_at`、`updated_at`。
4. 原始职位和标准职位分表存储。
5. `RawJob` 可追溯到 `JobSource`。
6. 标准职位可追溯到其来源信息，至少能关联到 `RawJob` 或等价来源映射。
7. `Recommendation` 可同时追溯到 `StudentProfile` 或学生账号，以及标准职位。
8. `JobFeedback` 可追溯到学生和职位，必要时可关联推荐结果。
9. `Notification` 可追溯到学生，并可选关联推荐结果或职位。
10. 关键状态字段使用枚举或受控字符串，避免自由文本状态扩散。

## 9. 风险与开放问题

1. 数据模型范围较大，若一次性把后续所有模块字段设计得过细，可能造成过早定型；建议首版只定义核心字段、关系、状态和必要 JSON 扩展字段。
2. `SQLAlchemy` 与 `SQLModel` 需要在技术设计中明确选择；若 `ISS-001` 已经安装了相关依赖，应优先复用。
3. `pgvector` 是否在本 issue 初始化需要权衡：它符合技术选型方向，但可能增加本地 PostgreSQL 扩展要求。
4. `RawJob` 到标准职位的关系可能是一对一、一对多或多来源合并关系；技术设计需要明确首版可追溯方案。
5. 反馈模型需要区分状态型反馈（如已收藏）和事件型反馈（如点击、曝光）；本 issue 可先建立最小可用结构，后续 `ISS-025`、`ISS-026` 再扩展。
6. 站内提醒属于 MVP 3，但本 issue 范围要求包含 `Notification`；应只建立基础表，不实现提醒生成逻辑。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点产出：

1. ORM 与迁移工具选择。
2. 详细表结构、字段、枚举、外键、唯一约束和索引。
3. `RawJob`、`JobSource`、标准职位之间的追溯关系设计。
4. `StudentProfile`、`Recommendation`、`JobFeedback`、`Notification` 的关系设计。
5. 空库迁移与测试验证方案。
