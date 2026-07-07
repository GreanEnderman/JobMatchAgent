# ISS-009 实现公司信息基础维护 - Implementation Plan

## 1. Files Or Modules Likely To Change

后端模型与服务：

1. `backend/app/models/companies.py`
2. `backend/app/models/jobs.py`
3. `backend/app/models/__init__.py`
4. `backend/app/jobs/standardization.py`
5. `backend/app/jobs/job_queries.py`
6. `backend/app/jobs/router.py`
7. `backend/app/users/service.py`
8. `backend/app/main.py`
9. 新增 `backend/app/companies/__init__.py`
10. 新增 `backend/app/companies/service.py`
11. 新增 `backend/app/companies/router.py`

迁移：

1. `backend/migrations/versions/`

测试：

1. `backend/tests/test_job_standardization_service.py`
2. `backend/tests/test_job_api.py`
3. `backend/tests/test_dev_account_api.py`
4. 新增 `backend/tests/test_company_services.py`
5. 新增 `backend/tests/test_company_api.py`
6. 如需要，更新 `backend/tests/test_models_metadata.py`
7. 如需要，更新 `backend/tests/test_migrations.py`

## 2. Build Order

建议按以下顺序实施，避免路由先写好但底层能力尚未稳定：

1. 先补 `Company` / `Job` relationship 和公司服务层。
2. 再把公司自动关联逻辑挂到标准职位入库链路。
3. 然后补职位详情查询能力。
4. 再新增公司查询与编辑 API。
5. 最后补回归测试、迁移验证和 API 验证。

原因：

1. 公司服务层是标准化链路和运营编辑接口的共同依赖。
2. 详情接口需要先有稳定的 `job.company` 关联。
3. 测试最后集中补齐，便于覆盖完整链路而不是局部逻辑。

## 3. Data Migration Order

### 3.1 第一步：确认是否需要实际 schema 迁移

检查现有 schema 是否已经具备：

1. `companies.normalized_name` 唯一约束
2. `jobs.company_id -> companies.id` 外键
3. `companies` 和 `jobs` 的当前字段已包含本 issue 所需字段

若以上都已存在：

1. 可以不新增真实字段迁移
2. 只更新 ORM relationship 和测试

若任一约束缺失：

1. 新增一个窄范围迁移文件修复缺口
2. 不在本次迁移中执行历史 `Job.company_id` 批量回填

### 3.2 第二步：保持历史数据兼容

实现时要允许以下历史状态继续工作：

1. `Job.company_name` 有值但 `company_id` 为空
2. `Company.data_quality` 仍为 `incomplete`
3. 老数据没有 `company_metadata` 扩展键

### 3.3 第三步：如需补数据，只做惰性回填

本 issue 内不写单独 backfill migration。

若实现过程中需要改善详情接口体验，可采用惰性策略：

1. 新标准化写入时回填 `company_id`
2. 老数据保持原样

## 4. API Implementation Order

### 4.1 实现公司服务层

新增 `backend/app/companies/service.py`，建议包含：

1. `normalize_company_name(value: str | None) -> str | None`
2. `derive_company_data_quality(...) -> JobQualityStatus`
3. `get_company(session, company_id)`
4. `get_or_create_company_by_name(session, company_name, created_from)`
5. `update_company(session, company_id, payload, operator_user)`

约束：

1. 公司名归一化策略与 `users.service.create_enterprise_account()` 保持一致或更稳健。
2. 官网字段做格式校验，但不做联网校验。
3. 并发创建通过唯一约束兜底。

### 4.2 统一企业账号创建逻辑

修改 `backend/app/users/service.py`：

1. `create_enterprise_account()` 改为复用公司服务层的查找或创建逻辑
2. 避免公司归一化规则在两个模块里分叉

目标：

1. 企业账号创建公司
2. 职位标准化创建公司

都走同一套 `Company` 归一化和质量初始化逻辑。

### 4.3 接入职位标准化链路

修改 `backend/app/jobs/standardization.py`：

1. 在 `build_standard_job_payload()` 后、`Job` 持久化前查找或创建 `Company`
2. 将 `job.company_id` 回填
3. 保留 `job.company_name` 作为职位快照
4. 在 `job.job_metadata` 记录：
   - `company_id`
   - `company_auto_created`

注意：

1. 若公司名无法归一化，允许 `company_id` 为空
2. 不能因此抛错阻断职位入库

### 4.4 扩展职位查询层

修改 `backend/app/jobs/job_queries.py`：

1. 新增 `get_job(session, job_id)` 或等价详情查询函数
2. 查询时 `selectinload(Job.company)`，避免 router 层额外拼接查询

### 4.5 新增职位详情接口

修改 `backend/app/jobs/router.py`：

1. 新增 `CompanySummary`
2. 新增 `JobDetailResponse`
3. 新增 `GET /dev/jobs/{job_id}`
4. 新增 `_serialize_job_detail()`

规则：

1. `company` 不存在时返回 `null`
2. 接口仍返回顶层 `company_name`

### 4.6 新增公司路由

新增 `backend/app/companies/router.py`：

1. `GET /dev/companies/{company_id}`
2. `PATCH /dev/companies/{company_id}`

同时修改 `backend/app/main.py`：

1. 注册 `companies` router

### 4.7 处理 operator 校验

首版实现建议：

1. `PATCH /dev/companies/{company_id}` 接收 `operator_user_id`
2. 在 service 层加载 `User`
3. 调用 `require_operator(user)`

这样可以复用现有 `users.service.require_operator()`，不额外引入认证中间件。

## 5. Frontend Implementation Order

本 issue 默认不做前端页面实现。

如果在编码阶段发现已有详情页或运营页非常容易接入，可按以下最小顺序：

1. 先消费职位详情接口中的 `company`
2. 再按需接入公司编辑 API

但如无现成页面，不扩展 UI 范围。

## 6. Test Implementation Order

### 6.1 服务层测试先行

先补 `backend/tests/test_company_services.py`，覆盖：

1. 同名公司复用
2. 新公司自动创建
3. 自动创建默认 `data_quality == incomplete`
4. 更新官网和规模后质量变为 `normal`
5. 清空官网或规模后回退 `incomplete`
6. 官网非法时报错

### 6.2 标准化链路测试

修改 `backend/tests/test_job_standardization_service.py`：

1. 标准化后 `job.company_id` 已写入
2. 复用已有 `Company`
3. `job.job_metadata` 记录公司自动创建标记
4. 公司名异常时不阻塞 `Job` 创建

### 6.3 API 测试

修改或新增：

1. `backend/tests/test_job_api.py`
   - `GET /dev/jobs/{job_id}` 返回公司信息
   - `company_id` 为空时详情仍返回 200
2. `backend/tests/test_company_api.py`
   - 查询公司详情
   - operator 可更新官网和规模
   - 非 operator 被拒绝

### 6.4 回归测试

检查：

1. `backend/tests/test_dev_account_api.py`
   - 企业账号创建仍能复用 / 创建公司
2. `backend/tests/test_migrations.py`
   - schema 仍可从迁移初始化

## 7. Manual Verification Path

实现完成后按以下顺序手动验证：

1. 创建一个 `operator` 账号，记下 `user_id`
2. 构造一条可标准化的 `RawJob`
3. 执行标准化后确认：
   - 生成 `Job`
   - 自动生成 `Company`
   - `job.company_id` 非空
4. 请求 `GET /dev/jobs/{job_id}`：
   - 返回顶层 `company_name`
   - 返回 `company` 对象
5. 请求 `PATCH /dev/companies/{company_id}`，传入官网和规模：
   - 返回更新后的公司信息
   - `data_quality` 从 `incomplete` 变为 `normal`
6. 再次请求 `GET /dev/jobs/{job_id}`：
   - 公司字段已更新

## 8. Constraints And Sequencing Notes

1. 不新增依赖。
2. 不把 `Company.data_quality` 拆成新枚举，避免本 issue 扩成跨模块重构。
3. 不在本 issue 中实现公司名重命名能力。
4. 不在本 issue 中实现历史 `Job.company_id` 补数据脚本。
5. 不提前实现 `ISS-012` 的完整正式职位详情 API，只补 `dev` 最小能力。
6. 若迁移文件实质为空，优先避免制造无效迁移。

## 9. Risks

1. `users.service` 与新公司服务层重构时，容易造成企业账号测试回归。
2. `jobs.router` 当前只做列表与 dev 接口，新增详情后要注意响应模型不要和后续 `ISS-012` 发生明显冲突。
3. 若测试 fixture 中大量职位没有 `company_id`，需要避免因为断言过强造成旧测试整体失效。
