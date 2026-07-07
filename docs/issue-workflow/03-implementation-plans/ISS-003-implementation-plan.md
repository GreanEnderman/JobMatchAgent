# ISS-003 Implementation Plan：实现用户角色与单一学校试点范围

## 1. Issue 信息

- Issue ID：`ISS-003`
- 标题：实现用户角色与单一学校试点范围
- 依据设计：`docs/issue-workflow/02-technical-designs/ISS-003-technical-design.md`
- 依赖：`ISS-002`

## 2. 预计变更文件

模型与迁移：

- `backend/app/models/jobs.py`
- `backend/app/models/schools.py`
- `backend/app/models/__init__.py`
- `backend/migrations/versions/0001_create_core_schema.py` 或 `backend/migrations/versions/0002_create_job_target_schools.py`

服务层：

- `backend/app/schools/service.py`
- `backend/app/users/service.py`
- `backend/app/jobs/service.py`

开发态 API：

- `backend/app/schools/router.py`
- `backend/app/users/router.py`
- `backend/app/jobs/router.py`
- `backend/app/main.py`

测试：

- `backend/tests/test_models_metadata.py`
- `backend/tests/test_user_scope_services.py`
- `backend/tests/test_dev_account_api.py`

## 3. 构建顺序

1. 先补 `JobTargetSchool` 模型和 relationship。
2. 再注册模型导出，确保 `Base.metadata` 能发现新表。
3. 处理迁移策略。
4. 添加服务层函数。
5. 添加开发态 API router。
6. 添加或更新测试。
7. 运行后端验证命令。

## 4. 数据迁移顺序

当前项目仍处早期，`0001_create_core_schema.py` 使用 `Base.metadata.create_all()`，理论上新增模型注册后空库迁移会自动创建 `job_target_schools`。

实施时采用保守判断：

1. 若仓库没有要求锁定 `0001`，直接让 `JobTargetSchool` 注册进 `Base.metadata`，并更新迁移测试覆盖新表。
2. 若测试或现有约定显示 `0001` 不应再变动，则新增：

```text
backend/migrations/versions/0002_create_job_target_schools.py
```

3. `job_target_schools` 创建顺序必须在 `jobs` 和 `schools` 之后。
4. downgrade 时先删除 `job_target_schools`，不影响 `jobs` 和 `schools`。

## 5. 模型实现顺序

1. 在 `backend/app/models/jobs.py` 新增 `JobTargetSchool`：
   - `job_id`
   - `school_id`
   - `UniqueConstraint("job_id", "school_id")`
   - `Index("ix_job_target_schools_job_id", "job_id")`
   - `Index("ix_job_target_schools_school_id", "school_id")`

2. 在 `Job` 增加：

```text
target_schools: Mapped[list["JobTargetSchool"]]
```

3. 在 `backend/app/models/schools.py` 增加 `TYPE_CHECKING` import 和 relationship：

```text
targeted_jobs: Mapped[list["JobTargetSchool"]]
```

4. 在 `backend/app/models/__init__.py` 导出 `JobTargetSchool`。

## 6. 服务实现顺序

### 6.1 `backend/app/schools/service.py`

实现：

```text
create_pilot_school(session, name, city=None) -> School
```

规则：

1. `name` 必填。
2. 同名学校存在时优先返回已有记录，保持 seed/dev 创建幂等。
3. 新学校默认 `status = active`。

### 6.2 `backend/app/users/service.py`

实现：

```text
create_student_account(session, payload) -> tuple[User, StudentAccount]
create_enterprise_account(session, payload) -> tuple[User, EnterpriseAccount]
create_operator_account(session, payload) -> User
is_operator(user) -> bool
require_operator(user) -> None
```

规则：

1. `create_student_account()` 必须校验 `school_id` 存在。
2. 缺少 `school_id` 抛出明确业务异常。
3. `create_enterprise_account()` 必须创建或复用 `Company`。
4. `Company.normalized_name` 使用 `strip().lower()` 的最小归一化。
5. `create_operator_account()` 只创建 `User(role=operator)`，不创建额外表。
6. `require_operator()` 对非 `operator` 抛出业务异常。

### 6.3 `backend/app/jobs/service.py`

实现：

```text
add_job_target_school(session, job_id, school_id) -> JobTargetSchool
```

规则：

1. 校验 `Job` 存在。
2. 校验 `School` 存在。
3. 已存在绑定时返回已有记录，保持幂等。
4. 新增绑定时写入 `job_target_schools`。

## 7. API 实现顺序

开发态 API 全部使用 `/dev/` 前缀。

1. `backend/app/schools/router.py`
   - `POST /dev/schools/pilot`

2. `backend/app/users/router.py`
   - `POST /dev/accounts/students`
   - `POST /dev/accounts/enterprises`
   - `POST /dev/accounts/operators`

3. `backend/app/jobs/router.py`
   - `POST /dev/jobs/{job_id}/target-schools`

4. `backend/app/main.py`
   - include 三个 router。

请求和响应 schema 可以先使用 Pydantic model 定义在各 router 文件内，避免为开发态 API 创建过早的 schema 层。

## 8. 测试实现顺序

### 8.1 模型测试

更新 `backend/tests/test_models_metadata.py`：

1. `CORE_TABLES` 加入 `job_target_schools`。
2. 断言 `student_accounts.school_id.nullable is False`。
3. 断言 `job_target_schools.job_id -> jobs`。
4. 断言 `job_target_schools.school_id -> schools`。
5. 断言 `UserRole` 三个值存在。

### 8.2 服务测试

新增 `backend/tests/test_user_scope_services.py`：

1. 使用 SQLAlchemy session fixture。
2. 创建试点学校并断言可复用。
3. 创建学生账号并断言 `school_id` 写入。
4. 缺少 `school_id` 时断言失败。
5. 创建企业账号并断言 `company_id` 写入。
6. 创建运营账号并断言 `require_operator()` 通过。
7. 学生或企业调用 `require_operator()` 失败。
8. 创建岗位后绑定目标学校，重复绑定返回同一关系。

### 8.3 API 测试

新增 `backend/tests/test_dev_account_api.py`：

1. `POST /dev/schools/pilot`。
2. `POST /dev/accounts/students`。
3. `POST /dev/accounts/students` 缺少 `school_id`。
4. `POST /dev/accounts/enterprises`。
5. `POST /dev/accounts/operators`。
6. `POST /dev/jobs/{job_id}/target-schools`。

若现有测试没有数据库 session 或 TestClient fixture，先补最小 fixture，保持在 `backend/tests/` 内，不引入新依赖。

## 9. 手动验证路径

本地有 PostgreSQL 时：

```text
cd backend
alembic upgrade head
python -m pytest
```

可选 API 验证：

```text
uvicorn app.main:app --reload
```

然后依次调用：

```text
POST /dev/schools/pilot
POST /dev/accounts/students
POST /dev/accounts/enterprises
POST /dev/accounts/operators
POST /dev/jobs/{job_id}/target-schools
```

## 10. 自动验证命令

实施完成后运行：

```text
cd backend
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

如果本地缺少真实 PostgreSQL，`alembic upgrade head` 可作为未验证项报告，但单元测试不应依赖生产数据库。

## 11. 风险控制

1. 不改动 `StudentProfile` 和 `Recommendation`，避免扩大范围。
2. 不新增正式认证依赖。
3. `/dev/` API 后续必须可通过配置禁用；本 issue 可以先在设计中保留风险，不强制实现配置开关。
4. 若 `0001` 是否可修改存在争议，优先新增 `0002`，避免重写既有迁移历史。
5. 若 API 测试需要较多数据库 fixture 改造，优先完成服务层测试，再以最小 API smoke test 覆盖路由。

## 12. 完成标准

1. 可以创建试点学校。
2. 可以创建 `student`、`enterprise`、`operator` 三类账号。
3. 学生账号缺少 `school_id` 时失败。
4. 企业账号关联 `Company`。
5. `operator` 可以通过运营角色判断。
6. `JobTargetSchool` 可以把企业岗位目标学校指向试点学校。
7. 模型、服务/API 测试通过。
8. 后端 lint、format check、typecheck 根据项目现有命令完成或如实记录缺口。
