# ISS-002 Implementation Plan：基础数据模型与数据库迁移

## 1. 目标

将 `ISS-002` 技术设计落地为可编码任务清单，范围仅限后端数据模型、数据库迁移、迁移配置和验证测试。

不实现业务 API、前端页面、采集任务、清洗任务、推荐算法、提醒生成、正式鉴权或 `pgvector`。

## 2. 可能变更文件

依赖与工具配置：

- `backend/pyproject.toml`
- `backend/alembic.ini`

数据库基础：

- `backend/app/core/database.py`
- `backend/app/models/__init__.py`
- `backend/app/models/base.py`
- `backend/app/models/enums.py`

业务模型：

- `backend/app/models/users.py`
- `backend/app/models/schools.py`
- `backend/app/models/companies.py`
- `backend/app/models/jobs.py`
- `backend/app/models/students.py`
- `backend/app/models/recommendations.py`
- `backend/app/models/feedback.py`
- `backend/app/models/notifications.py`

迁移：

- `backend/migrations/env.py`
- `backend/migrations/script.py.mako`
- `backend/migrations/versions/0001_create_core_schema.py`

测试：

- `backend/tests/test_models_metadata.py`
- `backend/tests/test_migrations.py`

可选文档更新：

- `README.md` 或 `backend/README.md`，仅在当前 README 已记录后端命令且需要补充 migration 命令时修改。

## 3. 构建顺序

1. 更新后端依赖。
2. 建立 SQLAlchemy 基础层。
3. 定义枚举。
4. 定义 ORM 模型。
5. 初始化 Alembic 配置。
6. 编写首个 schema migration。
7. 编写 metadata 与 migration 测试。
8. 运行静态检查与测试。
9. 在 PostgreSQL 可用时执行手动空库迁移验证。

## 4. 依赖实现顺序

更新 `backend/pyproject.toml`：

```text
sqlalchemy>=2.0
alembic>=1.13
psycopg[binary]>=3.1
```

保持现有 dev 依赖不变。

如果依赖尚未安装，后续实现阶段需要运行：

```text
cd backend
pip install -e .[dev]
```

若当前环境无法联网或无法安装依赖，应先完成代码变更，再将依赖安装失败作为验证 blocker 明确报告。

## 5. 数据库基础实现顺序

### 5.1 `backend/app/core/database.py`

实现内容：

1. 从 `app.core.config` 读取 `DATABASE_URL`。
2. 定义 SQLAlchemy `DeclarativeBase` 或从 `app.models.base` 导入统一 `Base`。
3. 提供 `engine` 创建函数或懒加载 helper。
4. 提供 `SessionLocal` 或 `sessionmaker`。

约束：

1. 不在 import 阶段强制连接数据库。
2. 不改变 `GET /health` 行为。
3. 测试导入模型时不要求 PostgreSQL 正在运行。

### 5.2 `backend/app/models/base.py`

实现内容：

1. `Base`。
2. `UUIDPrimaryKeyMixin`。
3. `TimestampMixin`。
4. 通用 `uuid4` 默认值。
5. `created_at` 和 `updated_at` 默认值与更新策略。

## 6. 模型实现顺序

### 6.1 `enums.py`

先实现所有枚举，避免各模型循环定义：

- `UserRole`
- `AccountStatus`
- `EnterpriseVerificationStatus`
- `JobSourceType`
- `SourceStatus`
- `RawJobFetchStatus`
- `RawJobParseStatus`
- `JobStatus`
- `JobQualityStatus`
- `JobType`
- `RecommendationLevel`
- `FeedbackAction`
- `NotificationType`
- `NotificationStatus`
- `NotificationChannel`

### 6.2 账号与组织模型

文件：

- `users.py`
- `schools.py`
- `companies.py`

实现：

1. `User`
2. `School`
3. `StudentAccount`
4. `Company`
5. `EnterpriseAccount`

注意：

1. `StudentAccount.user_id` 和 `EnterpriseAccount.user_id` 均为唯一。
2. `StudentAccount.school_id` 必须非空。
3. `EnterpriseAccount.company_id` 必须非空。

### 6.3 职位来源与职位模型

文件：

- `jobs.py`

实现：

1. `JobSource`
2. `RawJob`
3. `Job`
4. `JobRawJobLink`

注意：

1. `RawJob.source_id` 必须关联 `JobSource`。
2. `Job.primary_raw_job_id` 可空，但如果来自采集链路，应关联 `RawJob`。
3. `JobRawJobLink` 建立 `Job` 与多个 `RawJob` 的追溯关系。
4. `Job.duplicate_of_job_id` 自引用，支持后续去重 issue。

### 6.4 学生偏好与画像

文件：

- `students.py`

实现：

1. `StudentPreference`
2. `StudentProfile`

注意：

1. 每个 `StudentAccount` 首版最多一个 `StudentPreference`。
2. 每个 `StudentAccount` 首版最多一个 `StudentProfile`。
3. 复杂字段使用 JSONB，并提供空数组或空对象默认值。

### 6.5 推荐、反馈、提醒

文件：

- `recommendations.py`
- `feedback.py`
- `notifications.py`

实现：

1. `Recommendation`
2. `JobFeedback`
3. `Notification`

注意：

1. `Recommendation` 必须关联 `StudentAccount` 和 `Job`。
2. `Recommendation.student_profile_id` 可空，用于后续画像版本追溯。
3. `JobFeedback.recommendation_id` 可空。
4. `Notification.recommendation_id` 和 `Notification.job_id` 可空。

## 7. 迁移实现顺序

### 7.1 初始化 Alembic

创建：

```text
backend/alembic.ini
backend/migrations/env.py
backend/migrations/script.py.mako
backend/migrations/versions/
```

`env.py` 要求：

1. 将 `app.models` 导入，使 `Base.metadata` 包含全部模型。
2. 从配置层读取 `DATABASE_URL`。
3. 设置 `target_metadata = Base.metadata`。
4. 不硬编码数据库地址。

### 7.2 编写首个迁移

创建：

```text
backend/migrations/versions/0001_create_core_schema.py
```

迁移顺序：

1. 创建枚举类型。
2. 创建 `users`。
3. 创建 `schools`。
4. 创建 `companies`。
5. 创建 `student_accounts`。
6. 创建 `enterprise_accounts`。
7. 创建 `job_sources`。
8. 创建 `raw_jobs`。
9. 创建 `jobs`。
10. 创建 `job_raw_job_links`。
11. 创建 `student_preferences`。
12. 创建 `student_profiles`。
13. 创建 `recommendations`。
14. 创建 `job_feedback`。
15. 创建 `notifications`。
16. 创建索引、唯一约束和 `score` check constraint。

降级顺序反向执行。

## 8. API 实现顺序

本 issue 不实现业务 API。

保持：

```text
GET /health
```

不新增：

- `/users`
- `/schools`
- `/jobs`
- `/recommendations`
- `/notifications`

## 9. 前端实现顺序

无前端变更。

## 10. 测试实现顺序

### 10.1 `test_models_metadata.py`

覆盖：

1. `Base.metadata.tables` 包含核心表：
   - `users`
   - `schools`
   - `student_accounts`
   - `enterprise_accounts`
   - `companies`
   - `job_sources`
   - `raw_jobs`
   - `jobs`
   - `job_raw_job_links`
   - `student_preferences`
   - `student_profiles`
   - `recommendations`
   - `job_feedback`
   - `notifications`
2. 每张核心表包含：
   - `id`
   - `created_at`
   - `updated_at`
3. 关键外键存在：
   - `raw_jobs.source_id`
   - `jobs.primary_raw_job_id`
   - `recommendations.student_account_id`
   - `recommendations.job_id`
   - `job_feedback.recommendation_id`
   - `notifications.recommendation_id`

### 10.2 `test_migrations.py`

覆盖：

1. `backend/alembic.ini` 存在。
2. `backend/migrations/env.py` 存在。
3. `backend/migrations/versions/0001_create_core_schema.py` 存在。
4. 首个 migration 包含 `upgrade` 和 `downgrade`。

不在普通 pytest 中强制连接真实 PostgreSQL。

## 11. 验证顺序

标准验证：

```text
cd backend
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

手动 PostgreSQL 验证：

```text
cd backend
alembic upgrade head
alembic current
```

验收判定：

1. 普通测试无需 PostgreSQL 即可通过。
2. 有 PostgreSQL 时，空库迁移可以成功执行。
3. 迁移后核心表全部存在。
4. 职位、学生画像、推荐结果、原始职位、职位来源的追溯关系存在于外键或映射表中。

## 12. 风险控制

1. 避免在模型中加入后续业务逻辑方法。
2. 避免新增 API 或前端页面。
3. 避免启用 `pgvector`。
4. 避免引入 Docker Compose 或 CI。
5. 如果 PostgreSQL 不可用，只报告手动迁移未验证，不把普通测试设计成依赖外部服务。
6. 如果 SQLAlchemy enum 与 Alembic downgrade 复杂度过高，实现时可用受控字符串 + CHECK 约束，但必须在最终说明中记录偏离设计的原因。

## 13. 手动验收路径

1. 安装后端依赖。
2. 准备空 PostgreSQL 数据库 `jobmatch`。
3. 设置 `DATABASE_URL`。
4. 执行 `alembic upgrade head`。
5. 检查表：
   - `users`
   - `schools`
   - `student_accounts`
   - `companies`
   - `job_sources`
   - `raw_jobs`
   - `jobs`
   - `recommendations`
   - `job_feedback`
   - `notifications`
6. 执行 `alembic downgrade base`，确认迁移可回退。

## 14. 完成后交付说明

实现完成后的 handoff 需要包含：

1. 变更文件。
2. 新增依赖。
3. 创建的核心表。
4. 迁移命令。
5. 已运行的测试。
6. 未验证项，例如本地没有 PostgreSQL 时的空库迁移缺口。
