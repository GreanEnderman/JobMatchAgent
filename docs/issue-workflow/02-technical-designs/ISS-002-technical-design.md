# ISS-002 Technical Design：建立基础数据模型与数据库迁移

## 1. Issue 信息

- Issue ID：`ISS-002`
- 标题：建立基础数据模型与数据库迁移
- 类型：Data Model / Foundation Model
- 依赖：`ISS-001`
- 已批准范围：`docs/issue-workflow/01-issue-briefs/ISS-002-brief.md`

## 2. 已批准范围摘要

本 issue 建立后端首批数据库模型与迁移基础，为用户、学校、学生账号、企业账号、公司、职位来源、原始职位、标准职位、学生偏好、学生画像、推荐结果、学生反馈和站内提醒提供结构化存储。

本 issue 只交付 ORM 模型、数据库连接基础、迁移工具配置、首个 schema migration 和迁移验证测试。不实现业务 API、前端页面、采集任务、清洗任务、推荐算法、提醒生成或正式鉴权。

## 3. 受影响模块

后端：

- `backend/pyproject.toml`
- `backend/alembic.ini`
- `backend/migrations/`
- `backend/app/core/database.py`
- `backend/app/models/`
- `backend/tests/`

现有业务边界：

- `backend/app/users/`
- `backend/app/schools/`
- `backend/app/jobs/`
- `backend/app/recommendations/`
- `backend/app/tasks/`

这些目录在本 issue 中不承载 API 或业务逻辑，只消费统一模型基础。

## 4. 技术选择

### 4.1 ORM

采用 `SQLAlchemy 2.x`，不采用 `SQLModel`。

原因：

1. 当前后端仍是最小 FastAPI 骨架，没有既有 ORM 约束。
2. `SQLAlchemy 2.x` 与 `Alembic` 集成成熟，适合先建立数据库底座。
3. 数据模型包含较多外键、JSON 字段、枚举、唯一约束和索引，`SQLAlchemy` 表达能力更直接。
4. API schema 可在后续 issue 中使用 `Pydantic` 单独定义，避免把 ORM 模型和接口模型过早耦合。

新增依赖：

```text
sqlalchemy>=2.0
alembic>=1.13
psycopg[binary]>=3.1
```

### 4.2 迁移工具

采用 `Alembic`。

迁移目录：

```text
backend/migrations/
  env.py
  script.py.mako
  versions/
```

首个迁移命名建议：

```text
0001_create_core_schema.py
```

### 4.3 PostgreSQL 类型策略

1. 主键使用 `UUID`，应用层默认生成 `uuid.uuid4()`。
2. 时间字段使用 timezone-aware `DateTime`，数据库层对应 `TIMESTAMP WITH TIME ZONE`。
3. 可变结构字段使用 PostgreSQL `JSONB`，例如技能标签、解析字段、推荐解释、限制条件。
4. 状态字段使用 Python `Enum` + SQLAlchemy `Enum`，或受控字符串常量；首选数据库 enum，迁移中显式创建。
5. 本 issue 不启用 `pgvector`，避免空库迁移依赖额外 PostgreSQL extension。后续 `ISS-019` 再加入向量字段和 extension migration。

## 5. 通用模型约定

所有核心表包含：

```text
id UUID PRIMARY KEY
created_at TIMESTAMP WITH TIME ZONE NOT NULL
updated_at TIMESTAMP WITH TIME ZONE NOT NULL
```

建议基础 mixin：

```text
UUIDPrimaryKeyMixin
TimestampMixin
```

命名约定：

1. 数据库表名使用 snake_case 复数或业务自然名，本文统一使用复数表名。
2. ORM 类名使用 PascalCase，例如 `StudentProfile`。
3. 外键字段使用 `<target>_id`。
4. JSONB 字段命名使用复数或语义名，例如 `skills`、`constraints`、`match_reasons`。

## 6. 枚举与受控字符串

### 6.1 `UserRole`

```text
student
enterprise
operator
```

### 6.2 `AccountStatus`

```text
active
inactive
pending
disabled
```

### 6.3 `EnterpriseVerificationStatus`

```text
pending
verified
rejected
```

### 6.4 `JobSourceType`

```text
company_careers
school_job_board
college_job_board
enterprise_public_page
job_site_public_page
api
enterprise_direct
```

### 6.5 `SourceStatus`

```text
active
inactive
failed
```

### 6.6 `RawJobFetchStatus`

```text
fetched
failed
skipped
```

### 6.7 `RawJobParseStatus`

```text
pending
parsed
failed
```

### 6.8 `JobStatus`

```text
recruiting
closing_soon
closed
offline
abnormal
pending_review
duplicate
```

### 6.9 `JobQualityStatus`

```text
normal
incomplete
pending_review
duplicate
expired
source_abnormal
```

### 6.10 `JobType`

```text
internship
campus_fulltime
fulltime
other
```

### 6.11 `RecommendationLevel`

```text
high_match
worth_trying
cautious
not_recommended
```

### 6.12 `FeedbackAction`

```text
viewed
clicked
saved
unsaved
ignored
applied_marked
notification_clicked
```

### 6.13 `NotificationType`

```text
high_match_new
closing_soon
enterprise_targeted
system
```

### 6.14 `NotificationStatus`

```text
unread
read
archived
```

### 6.15 `NotificationChannel`

```text
in_app
```

本 issue 只允许 `in_app`，为后续微信触达保留扩展点但不实现外部推送。

## 7. 数据模型设计

### 7.1 `users`

用途：统一承载学生、企业和运营账号身份基础。

字段：

```text
id UUID PK
role UserRole NOT NULL
name VARCHAR(120) NOT NULL
email VARCHAR(255) NULL
phone VARCHAR(32) NULL
status AccountStatus NOT NULL DEFAULT active
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(email) WHERE email IS NOT NULL
UNIQUE(phone) WHERE phone IS NOT NULL
INDEX(role)
INDEX(status)
```

### 7.2 `schools`

用途：支持首期单一学校试点，并预留多学校扩展。

字段：

```text
id UUID PK
name VARCHAR(200) NOT NULL
city VARCHAR(120) NULL
status AccountStatus NOT NULL DEFAULT active
metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(name)
INDEX(city)
INDEX(status)
```

### 7.3 `student_accounts`

用途：学生账号扩展信息，绑定 `User` 与 `School`。

字段：

```text
id UUID PK
user_id UUID FK users.id NOT NULL
school_id UUID FK schools.id NOT NULL
student_number VARCHAR(80) NULL
major VARCHAR(160) NULL
grade VARCHAR(80) NULL
graduation_date DATE NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(user_id)
UNIQUE(school_id, student_number) WHERE student_number IS NOT NULL
INDEX(school_id)
INDEX(major)
INDEX(grade)
```

### 7.4 `companies`

用途：公司基础信息，供职位展示、企业账号绑定和推荐解释使用。

字段：

```text
id UUID PK
name VARCHAR(200) NOT NULL
normalized_name VARCHAR(200) NOT NULL
industry VARCHAR(120) NULL
size VARCHAR(80) NULL
website VARCHAR(500) NULL
financing_stage VARCHAR(80) NULL
description TEXT NULL
data_quality JobQualityStatus NOT NULL DEFAULT incomplete
metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(normalized_name)
INDEX(industry)
INDEX(data_quality)
```

### 7.5 `enterprise_accounts`

用途：企业账号扩展信息，绑定 `User` 与 `Company`。

字段：

```text
id UUID PK
user_id UUID FK users.id NOT NULL
company_id UUID FK companies.id NOT NULL
verification_status EnterpriseVerificationStatus NOT NULL DEFAULT pending
title VARCHAR(120) NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(user_id)
INDEX(company_id)
INDEX(verification_status)
```

### 7.6 `job_sources`

用途：记录职位采集来源配置，支撑 RawJob 来源追溯。

字段：

```text
id UUID PK
name VARCHAR(200) NOT NULL
source_type JobSourceType NOT NULL
base_url VARCHAR(1000) NOT NULL
priority INTEGER NOT NULL DEFAULT 100
crawl_frequency VARCHAR(80) NULL
status SourceStatus NOT NULL DEFAULT active
last_run_at TIMESTAMPTZ NULL
last_error TEXT NULL
metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(base_url)
INDEX(source_type)
INDEX(status)
INDEX(priority)
```

### 7.7 `raw_jobs`

用途：保存原始职位数据，不承担清洗、去重或推荐职责。

字段：

```text
id UUID PK
source_id UUID FK job_sources.id NOT NULL
raw_title TEXT NULL
raw_company TEXT NULL
raw_location TEXT NULL
raw_description TEXT NULL
raw_requirements TEXT NULL
raw_apply_method TEXT NULL
source_url VARCHAR(1000) NOT NULL
fetched_at TIMESTAMPTZ NOT NULL
fetch_status RawJobFetchStatus NOT NULL DEFAULT fetched
parse_status RawJobParseStatus NOT NULL DEFAULT pending
raw_payload JSONB NOT NULL DEFAULT '{}'
snapshot_text TEXT NULL
error_message TEXT NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(source_id, source_url)
INDEX(source_id)
INDEX(fetch_status)
INDEX(parse_status)
INDEX(fetched_at)
```

### 7.8 `jobs`

用途：标准职位主表，承载清洗后的可展示、可筛选、可推荐职位。

字段：

```text
id UUID PK
company_id UUID FK companies.id NULL
primary_raw_job_id UUID FK raw_jobs.id NULL
title VARCHAR(300) NOT NULL
company_name VARCHAR(200) NOT NULL
city VARCHAR(120) NULL
district VARCHAR(120) NULL
is_remote BOOLEAN NOT NULL DEFAULT false
industry VARCHAR(120) NULL
job_category VARCHAR(120) NULL
description TEXT NOT NULL
requirements TEXT NULL
skills JSONB NOT NULL DEFAULT '[]'
education_requirement VARCHAR(120) NULL
major_requirement TEXT NULL
salary_min INTEGER NULL
salary_max INTEGER NULL
salary_text VARCHAR(200) NULL
job_type JobType NOT NULL DEFAULT other
publish_time TIMESTAMPTZ NULL
deadline TIMESTAMPTZ NULL
apply_method JSONB NOT NULL DEFAULT '{}'
source_type JobSourceType NULL
source_url VARCHAR(1000) NULL
status JobStatus NOT NULL DEFAULT recruiting
quality_status JobQualityStatus NOT NULL DEFAULT incomplete
duplicate_of_job_id UUID FK jobs.id NULL
metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
INDEX(company_id)
INDEX(primary_raw_job_id)
INDEX(city)
INDEX(industry)
INDEX(job_category)
INDEX(job_type)
INDEX(status)
INDEX(quality_status)
INDEX(deadline)
INDEX(duplicate_of_job_id)
```

说明：

1. `primary_raw_job_id` 保存首个或主来源 RawJob，满足最小追溯。
2. 多来源合并通过 `job_raw_job_links` 记录。
3. `duplicate_of_job_id` 支持后续 `ISS-010` 的去重结果。
4. `apply_method` 使用 JSONB 存储外链、邮箱、二维码等多形态入口。

### 7.9 `job_raw_job_links`

用途：支持标准职位与多个 RawJob 的来源映射，避免把多来源合并塞进单字段。

字段：

```text
id UUID PK
job_id UUID FK jobs.id NOT NULL
raw_job_id UUID FK raw_jobs.id NOT NULL
link_type VARCHAR(40) NOT NULL DEFAULT source
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(job_id, raw_job_id)
INDEX(job_id)
INDEX(raw_job_id)
```

### 7.10 `student_preferences`

用途：存储学生主观求职偏好。

字段：

```text
id UUID PK
student_account_id UUID FK student_accounts.id NOT NULL
target_cities JSONB NOT NULL DEFAULT '[]'
target_industries JSONB NOT NULL DEFAULT '[]'
target_job_types JSONB NOT NULL DEFAULT '[]'
company_preferences JSONB NOT NULL DEFAULT '{}'
job_type_preference JobType NULL
salary_expectation VARCHAR(200) NULL
accept_remote BOOLEAN NULL
accept_relocation BOOLEAN NULL
accept_small_company BOOLEAN NULL
prefer_large_company BOOLEAN NULL
constraints JSONB NOT NULL DEFAULT '{}'
preference_tags JSONB NOT NULL DEFAULT '[]'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(student_account_id)
INDEX(student_account_id)
```

### 7.11 `student_profiles`

用途：存储学生经解析和确认后的客观能力画像。

字段：

```text
id UUID PK
student_account_id UUID FK student_accounts.id NOT NULL
school_name VARCHAR(200) NULL
major VARCHAR(160) NULL
grade VARCHAR(80) NULL
graduation_date DATE NULL
availability JSONB NOT NULL DEFAULT '{}'
internships JSONB NOT NULL DEFAULT '[]'
projects JSONB NOT NULL DEFAULT '[]'
skills JSONB NOT NULL DEFAULT '[]'
certificates JSONB NOT NULL DEFAULT '[]'
languages JSONB NOT NULL DEFAULT '[]'
target_directions JSONB NOT NULL DEFAULT '[]'
confirmed_fields JSONB NOT NULL DEFAULT '[]'
low_confidence_fields JSONB NOT NULL DEFAULT '[]'
profile_version INTEGER NOT NULL DEFAULT 1
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(student_account_id)
INDEX(student_account_id)
```

说明：本 issue 不保存简历文件本体；文件管理由后续 `ISS-016` 实现。

### 7.12 `recommendations`

用途：保存推荐结果，使职位、学生画像和解释可追溯。

字段：

```text
id UUID PK
student_account_id UUID FK student_accounts.id NOT NULL
student_profile_id UUID FK student_profiles.id NULL
job_id UUID FK jobs.id NOT NULL
score INTEGER NOT NULL
level RecommendationLevel NOT NULL
match_reasons JSONB NOT NULL DEFAULT '[]'
missing_requirements JSONB NOT NULL DEFAULT '[]'
risk_warnings JSONB NOT NULL DEFAULT '[]'
suggested_action VARCHAR(200) NULL
scoring_version VARCHAR(80) NOT NULL DEFAULT 'v1'
explanation_version VARCHAR(80) NULL
status VARCHAR(40) NOT NULL DEFAULT active
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
CHECK(score >= 0 AND score <= 100)
UNIQUE(student_account_id, job_id, scoring_version)
INDEX(student_account_id)
INDEX(student_profile_id)
INDEX(job_id)
INDEX(level)
INDEX(score)
```

说明：

1. `student_profile_id` 允许追踪推荐使用的画像版本。
2. `student_account_id` 保证即使画像后续重建，仍能查询学生推荐历史。

### 7.13 `job_feedback`

用途：保存学生对职位或推荐的关键行为反馈。

字段：

```text
id UUID PK
student_account_id UUID FK student_accounts.id NOT NULL
job_id UUID FK jobs.id NOT NULL
recommendation_id UUID FK recommendations.id NULL
action FeedbackAction NOT NULL
metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
INDEX(student_account_id)
INDEX(job_id)
INDEX(recommendation_id)
INDEX(action)
INDEX(created_at)
```

说明：

1. 首版采用事件型记录，满足 `ISS-025`、`ISS-026` 扩展。
2. 收藏等状态型行为后续可通过最新事件聚合，或另建状态表；本 issue 不额外建状态表。

### 7.14 `notifications`

用途：保存站内提醒基础数据。

字段：

```text
id UUID PK
student_account_id UUID FK student_accounts.id NOT NULL
job_id UUID FK jobs.id NULL
recommendation_id UUID FK recommendations.id NULL
notification_type NotificationType NOT NULL
channel NotificationChannel NOT NULL DEFAULT in_app
title VARCHAR(200) NOT NULL
content TEXT NOT NULL
status NotificationStatus NOT NULL DEFAULT unread
metadata JSONB NOT NULL DEFAULT '{}'
read_at TIMESTAMPTZ NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
INDEX(student_account_id)
INDEX(job_id)
INDEX(recommendation_id)
INDEX(notification_type)
INDEX(channel)
INDEX(status)
INDEX(created_at)
```

说明：本 issue 只创建数据结构，不生成提醒、不发送微信消息。

## 8. 关系与追溯路径

### 8.1 原始职位到标准职位

最小路径：

```text
JobSource -> RawJob -> Job.primary_raw_job_id
```

多来源路径：

```text
JobSource -> RawJob -> JobRawJobLink -> Job
```

该设计支持：

1. 一个 RawJob 生成一个标准 Job。
2. 多个 RawJob 合并成一个标准 Job。
3. 后续去重时保留主 Job 与重复 Job 的关系。

### 8.2 学生画像到推荐结果

```text
User -> StudentAccount -> StudentProfile -> Recommendation -> Job
```

同时：

```text
Recommendation.student_account_id -> StudentAccount
Recommendation.student_profile_id -> StudentProfile
```

这样即使学生画像更新，也能保留当次推荐的画像版本线索。

### 8.3 反馈与推荐

```text
StudentAccount -> JobFeedback -> Job
StudentAccount -> JobFeedback -> Recommendation
```

`recommendation_id` 可为空，以支持学生从普通职位列表进入后产生反馈。

### 8.4 提醒与推荐

```text
StudentAccount -> Notification -> Recommendation -> Job
StudentAccount -> Notification -> Job
```

`recommendation_id` 和 `job_id` 均可为空，但业务生成提醒时至少应提供一个目标；本 issue 可只在模型层保留可空关系。

## 9. API 变化

本 issue 不新增业务 API。

可选内部能力：

1. `GET /health` 不强制检查数据库，保持 `ISS-001` 行为。
2. 后续若需要数据库健康检查，应在单独 issue 中增加 `/health/db` 或扩展健康检查策略。

## 10. 前端变化

无。

## 11. 异步任务变化

无。

本 issue 仅创建任务未来依赖的数据结构，不实现 RQ、Celery、采集、清洗、推荐重算或提醒生成。

## 12. AI 能力变化

无。

本 issue 不调用 OpenAI，不实现 JD 解析、简历解析或推荐解释。

## 13. 权限与状态流转

本 issue 不实现权限检查，但模型需支持后续状态流转。

关键状态流转预期：

1. `User.status`：`pending -> active -> disabled`。
2. `EnterpriseAccount.verification_status`：`pending -> verified` 或 `pending -> rejected`。
3. `JobSource.status`：`active -> failed -> active` 或 `active -> inactive`。
4. `RawJob.parse_status`：`pending -> parsed` 或 `pending -> failed`。
5. `Job.status`：`pending_review -> recruiting -> closing_soon -> closed/offline/abnormal`。
6. `Job.quality_status`：`incomplete -> normal` 或 `normal -> duplicate/expired/source_abnormal`。
7. `Notification.status`：`unread -> read -> archived`。

## 14. 错误处理

本 issue 主要错误面是配置、迁移和数据库连接。

设计要求：

1. `DATABASE_URL` 缺失时复用 `ISS-001` 配置层清晰报错规则。
2. Alembic 读取 `DATABASE_URL`，不得硬编码本地数据库地址。
3. 数据库连接创建集中在 `app/core/database.py`。
4. 迁移失败时保留 Alembic 原始错误，不吞掉异常。
5. 测试中不得依赖真实生产数据库。

## 15. 可观测性与审计要求

本 issue 只提供审计可追溯字段，不实现日志或审计表。

必须满足：

1. 所有核心表有 `created_at` 和 `updated_at`。
2. `RawJob` 保存 `source_id`、`source_url`、`fetched_at`、`raw_payload` 或 `snapshot_text`。
3. `Recommendation` 保存 `scoring_version` 和可解释字段。
4. `JobFeedback` 记录行为 `action` 与发生时间。
5. `Notification` 记录 `channel`、`status` 和 `read_at`。

`ISS-033` 将进一步建立任务日志、AI 调用日志和审核操作审计。

## 16. 测试计划

### 16.1 单元测试

新增测试建议：

```text
backend/tests/test_models_metadata.py
```

覆盖：

1. `Base.metadata` 包含所有核心表。
2. 所有核心表包含 `id`、`created_at`、`updated_at`。
3. 关键外键存在。
4. 关键枚举值与设计一致。

### 16.2 迁移测试

新增测试建议：

```text
backend/tests/test_migrations.py
```

覆盖：

1. Alembic 配置可加载。
2. 首个 revision 文件存在。
3. 迁移 metadata 与 ORM metadata 不缺核心表。

若本地无 PostgreSQL，不能阻塞普通测试；可将真实空库迁移验证作为手动验证命令。

### 16.3 手动验证

在可用 PostgreSQL 环境中执行：

```text
cd backend
alembic upgrade head
alembic current
```

预期：

1. 空库迁移成功。
2. `alembic current` 显示 head revision。
3. 核心表均已创建。

### 16.4 现有质量命令

保持并通过：

```text
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

## 17. 实施清单

1. 更新 `backend/pyproject.toml`，加入 `SQLAlchemy`、`Alembic`、`psycopg`。
2. 新建 `backend/app/core/database.py`，集中定义 engine/session/base metadata。
3. 新建 `backend/app/models/`：
   - `base.py`
   - `enums.py`
   - `users.py`
   - `schools.py`
   - `companies.py`
   - `jobs.py`
   - `students.py`
   - `recommendations.py`
   - `feedback.py`
   - `notifications.py`
   - `__init__.py`
4. 初始化 `Alembic` 配置：
   - `backend/alembic.ini`
   - `backend/migrations/env.py`
   - `backend/migrations/script.py.mako`
   - `backend/migrations/versions/0001_create_core_schema.py`
5. 在迁移中创建枚举类型、核心表、外键、唯一约束和索引。
6. 新增模型 metadata 测试。
7. 新增迁移配置测试。
8. 在有 PostgreSQL 的环境中手动执行空库迁移。
9. 运行后端现有 lint、format、typecheck、test。

## 18. 兼容性说明

1. 不改变 `GET /health` 响应。
2. 不改变现有前端。
3. 不要求本地开发必须启动 PostgreSQL 才能运行基础单元测试。
4. 不启用 `pgvector`，后续 `ISS-019` 可通过独立 migration 添加。
5. 不引入 Docker Compose，符合 `ISS-001` non-goals。

## 19. 剩余风险

1. 首个 schema 范围较大，迁移文件会比较长；实现时应保持字段直接、避免把后续业务规则写进模型。
2. PostgreSQL enum 后续修改需要谨慎迁移；如果实现复杂度过高，可退回受控字符串 + CHECK 约束。
3. `JobFeedback` 采用事件型模型，后续收藏状态查询可能需要聚合或补充状态表。
4. `Notification` 提前进入数据底座，但生成逻辑属于后续 MVP 3；实现时不得顺手添加提醒任务。
5. 真实空库迁移依赖本地 PostgreSQL 可用；若开发环境没有数据库，只能完成配置和静态/单元验证。

## 20. 下一步

进入 Step 3 Implementation Plan，将本设计拆成具体文件变更、迁移编写顺序、测试顺序和手动验证路径。
