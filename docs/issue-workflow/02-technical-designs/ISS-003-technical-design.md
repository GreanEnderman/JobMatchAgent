# ISS-003 Technical Design：实现用户角色与单一学校试点范围

## 1. Issue 信息

- Issue ID：`ISS-003`
- 标题：实现用户角色与单一学校试点范围
- 类型：Data Model / Foundation Model
- 依赖：`ISS-002`
- 已批准范围：`docs/issue-workflow/01-issue-briefs/ISS-003-brief.md`

## 2. 已批准范围摘要

本 issue 在 `ISS-002` 的数据底座上实现首期单一学校试点和三类账号创建能力。系统需要支持创建一个试点学校，创建 `student`、`enterprise`、`operator` 三类账号，保证学生账号必须绑定 `school_id`，企业账号可关联 `Company`，运营账号可识别为可访问运营功能的角色。

本 issue 允许使用简化认证或开发态账号体系，但不实现生产级登录、会话、密码、OAuth、短信登录或完整 RBAC。学校试点范围不能写死在学生画像或推荐结构中，企业岗位目标学校需要通过可扩展结构指向试点学校。

## 3. 现有实现复用判断

`ISS-002` 已落地以下基础能力，可直接复用：

1. `backend/app/models/enums.py` 已包含 `UserRole.STUDENT`、`UserRole.ENTERPRISE`、`UserRole.OPERATOR`。
2. `backend/app/models/users.py` 已包含 `User`、`StudentAccount`、`EnterpriseAccount`。
3. `StudentAccount.school_id` 已是 `ForeignKey("schools.id")` 且 `nullable=False`。
4. `EnterpriseAccount.company_id` 已是 `ForeignKey("companies.id")` 且 `nullable=False`。
5. `backend/app/models/schools.py` 已包含 `School`。
6. `backend/app/models/jobs.py` 已包含 `Job`，但尚未包含岗位目标学校结构。
7. 初始 migration 使用 `Base.metadata.create_all()`，新增模型注册到 `Base.metadata` 后会进入迁移创建范围；若后续采用显式 migration，应单独生成 `0002`。

因此本 issue 不重复创建用户角色模型、学校模型、学生账号模型或企业账号模型，而是在服务/API/测试层补齐创建语义，并新增岗位目标学校关联结构。

## 4. 受影响模块

后端：

- `backend/app/models/jobs.py`
- `backend/app/models/__init__.py`
- `backend/app/users/`
- `backend/app/schools/`
- `backend/app/jobs/`
- `backend/app/main.py`
- `backend/tests/`

可选迁移：

- 若当前开发阶段允许修改 `0001_create_core_schema.py`，则新增模型随 `Base.metadata.create_all()` 创建。
- 若已视为发布后的 schema，则新增 `backend/migrations/versions/0002_create_job_target_schools.py`。

## 5. 数据模型变更

### 5.1 保持不变的模型

`User`：

```text
role UserRole NOT NULL
```

角色枚举保持：

```text
student
enterprise
operator
```

`School` 保持现有结构，首期试点学校用普通 `schools` 记录表达。是否为试点学校可以先通过配置或 seed 语义表达，不新增 `is_pilot` 字段，避免把首期运营状态耦合进学校实体。

`StudentAccount.school_id` 保持 `NOT NULL`。这是学生账号不能缺少学校归属的核心数据库约束。

`EnterpriseAccount.company_id` 保持 `NOT NULL`。首期企业账号必须关联公司；如果未来允许企业先注册后补公司，应另起 issue 调整约束。

### 5.2 新增 `job_target_schools`

用途：表达企业岗位可以面向一个或多个学校。首期只创建一条指向试点学校的记录；后续多学校扩展只需插入多条记录，不需要重构 `Job` 或 `StudentProfile`。

字段：

```text
id UUID PK
job_id UUID FK jobs.id NOT NULL
school_id UUID FK schools.id NOT NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

```text
UNIQUE(job_id, school_id)
INDEX(job_id)
INDEX(school_id)
```

关系：

```text
Job -> JobTargetSchool -> School
School -> JobTargetSchool -> Job
```

设计理由：

1. 不使用 `jobs.target_school_id`，因为单字段会在多学校定向时需要重构。
2. 不使用 `jobs.metadata` 或 JSONB 保存目标学校，因为学校 ID 需要外键约束和索引。
3. 关联表可以直接支撑后续企业定向、推荐过滤和运营统计。

## 6. API 变更

本 issue 可采用开发态 API。建议所有接口挂在显式开发路径下，避免被误认为生产认证体系。

### 6.1 创建试点学校

```text
POST /dev/schools/pilot
```

请求：

```json
{
  "name": "试点学校名称",
  "city": "城市"
}
```

行为：

1. 若同名学校已存在，返回已有学校或返回 `409`，技术实现时二选一并在测试中固定。
2. 创建 `School.status = active`。
3. 返回学校基础信息。

### 6.2 创建学生账号

```text
POST /dev/accounts/students
```

请求：

```json
{
  "name": "学生姓名",
  "email": "student@example.com",
  "school_id": "<uuid>",
  "major": "专业",
  "grade": "年级"
}
```

行为：

1. 创建 `User.role = student`。
2. 创建 `StudentAccount` 并绑定 `school_id`。
3. 缺少 `school_id` 或学校不存在时返回 `400` 或 `404`。
4. 不创建密码，不创建 session。

### 6.3 创建企业账号

```text
POST /dev/accounts/enterprises
```

请求：

```json
{
  "name": "联系人姓名",
  "email": "hr@example.com",
  "company_name": "公司名称",
  "title": "招聘负责人"
}
```

行为：

1. 创建或复用 `Company`。
2. 创建 `User.role = enterprise`。
3. 创建 `EnterpriseAccount` 并绑定 `company_id`。
4. `verification_status` 默认 `pending`。

### 6.4 创建运营账号

```text
POST /dev/accounts/operators
```

请求：

```json
{
  "name": "运营姓名",
  "email": "ops@example.com"
}
```

行为：

1. 创建 `User.role = operator`。
2. 不创建独立 `OperatorAccount` 表。
3. 运营功能访问判断使用 `User.role == operator`。

### 6.5 设置岗位目标学校

若当前没有岗位发布 API，本 issue 可以提供内部服务函数和测试，不必暴露业务 API。若需要开发态 API，可采用：

```text
POST /dev/jobs/{job_id}/target-schools
```

请求：

```json
{
  "school_id": "<uuid>"
}
```

行为：

1. 校验 `Job` 存在。
2. 校验 `School` 存在。
3. 创建 `JobTargetSchool(job_id, school_id)`。
4. 重复绑定时保持幂等或返回 `409`，技术实现时固定一种行为。

## 7. 服务层设计

建议新增轻量服务函数，API 只做请求解析和错误映射：

```text
backend/app/schools/service.py
backend/app/users/service.py
backend/app/jobs/service.py
```

核心函数：

```text
create_pilot_school(session, payload) -> School
create_student_account(session, payload) -> tuple[User, StudentAccount]
create_enterprise_account(session, payload) -> tuple[User, EnterpriseAccount]
create_operator_account(session, payload) -> User
require_operator(user) -> None
add_job_target_school(session, job_id, school_id) -> JobTargetSchool
```

服务层必须保证：

1. 学生创建时显式要求 `school_id`。
2. 企业账号创建时显式创建或绑定 `Company`。
3. 运营账号只依赖 `User.role`，不提前引入新表。
4. 岗位目标学校使用关联表。

## 8. 前端变更

无。

本 issue 不实现用户管理或运营后台页面。后续若需要前端演示，可在单独 issue 中接入这些开发态 API。

## 9. 异步任务变更

无。

## 10. AI 能力变更

无。

## 11. 权限与状态流转

本 issue 不实现生产级权限系统，只提供最小角色判断：

```text
operator -> 可以访问运营功能
student -> 可以访问学生功能
enterprise -> 可以访问企业功能
```

首期建议实现为普通函数：

```text
is_operator(user) -> bool
require_operator(user) -> None
```

未来接入正式认证后，该函数可以成为 FastAPI dependency 的内部判断逻辑，不需要重构业务代码。

状态字段沿用 `ISS-002`：

1. `User.status` 默认 `active`。
2. `School.status` 默认 `active`。
3. `EnterpriseAccount.verification_status` 默认 `pending`。

## 12. 错误处理

1. 学生账号缺少 `school_id`：返回 `400`，错误码建议 `student_school_required`。
2. `school_id` 不存在：返回 `404`，错误码建议 `school_not_found`。
3. 企业账号缺少公司信息：返回 `400`，错误码建议 `company_required`。
4. 账号 email 冲突：返回 `409`，错误码建议 `account_email_exists`。
5. 岗位目标学校重复绑定：建议幂等返回已有记录；若实现更简单，也可返回 `409`，但测试必须固定。
6. 非 `operator` 访问运营功能：返回 `403`，错误码建议 `operator_required`。

## 13. 可观测性与审计要求

本 issue 不新增审计表或日志系统。

最低要求：

1. 创建的 `User`、`School`、`StudentAccount`、`EnterpriseAccount`、`JobTargetSchool` 均继承 `created_at`、`updated_at`。
2. 开发态 API 路径必须带 `/dev/` 前缀，便于后续生产环境禁用或替换。
3. 不在日志中输出敏感认证信息；本 issue 不处理密码。

## 14. 测试计划

### 14.1 模型测试

更新或新增 `backend/tests/test_models_metadata.py`：

1. `job_target_schools` 注册在 `Base.metadata`。
2. `job_target_schools` 包含 `id`、`created_at`、`updated_at`。
3. `job_target_schools.job_id` 外键指向 `jobs`。
4. `job_target_schools.school_id` 外键指向 `schools`。
5. `student_accounts.school_id` 仍为非空。
6. `UserRole` 包含 `student`、`enterprise`、`operator`。

### 14.2 服务测试

新增 `backend/tests/test_user_scope_services.py`：

1. 可以创建试点学校。
2. 可以创建学生账号，且 `User.role == student`。
3. 创建学生账号缺少 `school_id` 时失败。
4. 可以创建企业账号，并关联 `Company`。
5. 可以创建运营账号，且 `require_operator()` 通过。
6. 非运营账号调用 `require_operator()` 失败。
7. 可以给岗位添加目标学校，目标学校指向试点学校。

### 14.3 API 测试

如果实现开发态 API，新增 `backend/tests/test_dev_account_api.py`：

1. `POST /dev/schools/pilot` 成功。
2. `POST /dev/accounts/students` 成功。
3. `POST /dev/accounts/students` 缺少 `school_id` 返回失败。
4. `POST /dev/accounts/enterprises` 成功。
5. `POST /dev/accounts/operators` 成功。
6. `POST /dev/jobs/{job_id}/target-schools` 成功。

### 14.4 质量命令

```text
cd backend
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

## 15. 实施清单

1. 在 `backend/app/models/jobs.py` 新增 `JobTargetSchool`。
2. 在 `Job` 上增加 `target_schools` relationship。
3. 在 `backend/app/models/schools.py` 上增加 `targeted_jobs` relationship。
4. 在 `backend/app/models/__init__.py` 导出 `JobTargetSchool`。
5. 根据迁移策略更新当前 migration 或新增 `0002_create_job_target_schools.py`。
6. 新增 `backend/app/schools/service.py`，实现 `create_pilot_school()`。
7. 新增 `backend/app/users/service.py`，实现三类账号创建和 `require_operator()`。
8. 新增 `backend/app/jobs/service.py`，实现 `add_job_target_school()`。
9. 可选新增开发态 API router，并挂载到 `backend/app/main.py`。
10. 新增或更新模型、服务、API 测试。
11. 运行后端测试、lint、format check、typecheck。

## 16. 兼容性说明

1. 不改变 `User`、`School`、`StudentAccount`、`EnterpriseAccount` 已有字段。
2. 不改变 `StudentProfile`，学校归属继续从 `StudentAccount.school_id` 追溯。
3. 不改变 `Recommendation`，后续学校过滤可通过 `Recommendation.student_account_id -> StudentAccount.school_id` 追溯。
4. 企业岗位目标学校使用 `job_target_schools`，支持从一个学校自然扩展到多个学校。
5. 不引入新依赖。

## 17. 剩余风险

1. 当前 migration 使用 `Base.metadata.create_all()`，在真实生产场景中不适合长期维护差异迁移；但当前项目仍处早期，可以作为 ISS-002 延续。若团队希望严格 migration，应在本 issue 新增 `0002`。
2. 开发态 API 需要防止未来误暴露到生产环境；后续应通过配置禁用 `/dev/` 路由。
3. `Company.normalized_name` 的生成规则需要实现时确定，建议用简单 lowercase/trim，不引入复杂归一化。
4. `operator` 暂无独立 profile 表；若后续运营人员需要组织、权限组、审计配置，应另起 issue。

## 18. 下一步

进入 Step 3 Implementation Plan，将本设计拆成具体文件修改顺序、迁移处理、测试实现顺序和手动验证路径。
