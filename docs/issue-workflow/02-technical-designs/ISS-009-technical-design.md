# ISS-009 实现公司信息基础维护 - Technical Design

## 1. Issue ID 与标题

- Issue ID: `ISS-009`
- 标题: 实现公司信息基础维护

## 2. Approved Scope Summary

基于已批准的 Step 1 brief，本次技术设计覆盖以下范围：

1. 在标准职位入库阶段按职位公司名称自动关联或创建 `Company`。
2. 支持维护 `Company.industry`、`Company.size`、`Company.website`、`Company.description`。
3. 为运营方提供公司信息编辑接口。
4. 为职位详情接口补充公司基础信息返回。
5. 保证公司信息不完整时不阻塞职位详情展示。
6. 明确 `Company.data_quality` 的首版判定和兼容策略。

不包含完整的公司后台页面、外部公司资料补全、复杂公司去重策略，也不提前实现推荐模块对公司质量字段的评分逻辑。

## 3. Affected Modules

后端：

1. `backend/app/models/companies.py`
2. `backend/app/models/jobs.py`
3. `backend/app/jobs/standardization.py`
4. `backend/app/jobs/router.py`
5. `backend/app/jobs/job_queries.py`
6. 新增或扩展公司服务层，建议放在 `backend/app/companies/`
7. `backend/app/users/service.py`
8. `backend/app/main.py`

测试：

1. `backend/tests/` 下公司、职位标准化、职位详情相关测试

前端：

1. 本 issue 不强制实现完整页面
2. 若仓库已有运营端调用层，可在后续 issue 消费本次新增 API

## 4. Data Model Changes

### 4.1 `Company` 模型

现状：

1. `Company` 已存在 `name`、`normalized_name`、`industry`、`size`、`website`、`description`、`data_quality`。
2. `data_quality` 当前复用 `JobQualityStatus`。
3. 缺少与 `Job` 的 relationship。

设计：

1. 保留现有字段，不新增首版业务字段。
2. 在 `Company` 增加：
   - `jobs: relationship(back_populates="company")`
3. `Company.data_quality` 首版继续复用 `JobQualityStatus`，只使用以下语义子集：
   - `incomplete`: 公司资料不完整
   - `normal`: 公司资料基本完整
4. 明确首版不在 `Company` 上使用：
   - `expired`
   - `duplicate`
   - `source_abnormal`
5. 在 `company_metadata` 中记录首版辅助元信息，建议包含：
   - `created_from`: `job_standardization` 或 `enterprise_account`
   - `quality_notes`: `list[str]`
   - `last_enriched_from`: `operator_update` 等

### 4.2 `Job` 模型

现状：

1. `Job` 已有 `company_id`、`company_name`。
2. 当前标准化链路只写入 `company_name`，没有保证 `company_id` 关联。

设计：

1. 保持 `company_name` 继续作为职位快照字段。
2. `company_id` 在可识别公司名时尽量回填。
3. 在 `Job` 增加：
   - `company: relationship(back_populates="jobs")`
4. 保持 `company_id` 可空，原因：
   - 历史数据可能未回填
   - 极端情况下公司名无法有效归一化
   - 公司记录缺失不能阻塞职位展示

### 4.3 Migration

需要新增数据库迁移，内容包括：

1. 若尚未由 ORM 自动生成 relationship 对应约束，则无需表结构新增字段。
2. 若迁移体系已接入，仅需确认：
   - `jobs.company_id -> companies.id` 外键已存在
   - `companies.normalized_name` 唯一约束已存在
3. 若缺少索引，可补充：
   - `ix_companies_normalized_name`
   说明：若唯一约束已隐含索引，可不重复创建。

首版不在迁移中批量回填历史 `Job.company_id`，改为独立补数据函数或后续 issue 处理，避免把 ISS-009 范围扩大成历史治理任务。

## 5. API Changes

### 5.1 新增职位详情接口

新增 dev 风格详情接口：

- `GET /dev/jobs/{job_id}`

原因：

1. 当前仓库已有 `GET /dev/jobs` 列表接口，但没有详情接口。
2. `ISS-012` 未来会建设更完整的职位库查询 API，本次先补最小可用详情接口，满足 `ISS-009` 验收标准。

响应结构建议：

```text
JobDetailResponse
- id
- title
- company_name
- city
- district
- industry
- job_category
- description
- requirements
- skills
- education_requirement
- major_requirement
- salary_min
- salary_max
- salary_text
- job_type
- publish_time
- deadline
- apply_method
- source_type
- source_url
- status
- quality_status
- company: CompanySummary | None
- created_at
- updated_at
```

其中：

```text
CompanySummary
- id
- name
- industry
- size
- website
- description
- data_quality
```

规则：

1. `job.company_id` 有值且能查到 `Company` 时返回 `company` 对象。
2. `job.company_id` 为空时返回 `company: null`，同时保留顶层 `company_name`。
3. 详情接口不因为 `company` 缺失报错。

### 5.2 新增公司详情接口

新增：

- `GET /dev/companies/{company_id}`

用途：

1. 支撑运营方查看公司资料。
2. 便于后续运营页和调试验证。

响应建议复用 `CompanySummary` 扩展为 `CompanyDetailResponse`：

```text
CompanyDetailResponse
- id
- name
- normalized_name
- industry
- size
- website
- description
- data_quality
- created_at
- updated_at
```

### 5.3 新增公司编辑接口

新增：

- `PATCH /dev/companies/{company_id}`

请求体：

```text
CompanyUpdate
- industry?: str | null
- size?: str | null
- website?: str | null
- description?: str | null
```

规则：

1. 仅允许更新本 issue 范围内字段。
2. `name` 与 `normalized_name` 首版不允许通过此接口修改，避免引入公司重命名与去重复杂度。
3. 字段允许置空，置空后重新计算 `data_quality`。

错误语义：

1. `company_not_found` -> 404
2. `operator_required` -> 403
3. `company_website_invalid` -> 400

## 6. Frontend Changes

本 issue 的后端能力需要能被前端消费，但首版不强制新增完整页面。

若在本轮顺手补前端，建议最小范围如下：

1. 运营页面增加公司编辑表单不是必需项。
2. 职位详情页若已存在，可展示：
   - 公司名称
   - 行业
   - 规模
   - 官网
   - 描述
3. 若前端还没有职位详情页面，本 issue 只提供 API，不扩展 UI 范围。

## 7. Async Task Changes

本 issue 不新增异步任务。

但标准职位入库链路中的公司关联逻辑会挂在现有同步标准化函数中执行。

## 8. AI Capability Changes

本 issue 不新增 AI 能力。

仅为后续推荐解释预留公司资料质量信号：

1. `Company.data_quality`
2. `company_metadata.quality_notes`

## 9. Permissions And State Transitions

### 9.1 权限

首版采用与当前仓库一致的 dev 风格和轻量角色判断：

1. 公司编辑接口要求 `operator` 身份。
2. 详情接口默认可读。

实现建议：

1. 新增一个 dev 用的 `operator_user_id` 查询参数，或沿用仓库现有用户注入方式。
2. 在 service 层统一调用 `require_operator()`。

说明：

1. 当前仓库尚未形成完整认证中间件。
2. 因此 Step 4 实现阶段可以采用与现有风格一致的显式 dev 校验，不在本 issue 引入完整鉴权体系。

### 9.2 状态与质量变更

`Company.data_quality` 首版规则：

1. 自动创建公司时默认 `incomplete`
2. 当以下字段满足最小完整度时，置为 `normal`：
   - `name`
   - `website`
   - `size`
3. `industry` 和 `description` 缺失不阻止进入 `normal`
4. 如果后续运营将 `website` 或 `size` 清空，重新回退为 `incomplete`

设计理由：

1. 验收标准明确要求运营可补充官网和规模。
2. 推荐解释更依赖“是否具备最基础可识别公司画像”，而不是一开始就追求高完整度。

辅助元信息建议：

1. `quality_notes` 可记录：
   - `missing_website`
   - `missing_size`
   - `missing_industry`
   - `missing_description`

## 10. Error Handling

### 10.1 公司自动创建 / 关联

标准化时：

1. 若公司名归一化成功，则执行查找或创建。
2. 若公司名为空或只剩无效文本：
   - 不创建公司
   - `job.company_id` 保持为空
   - `job.company_name` 保持已有快照值

### 10.2 官网校验

`website` 更新时：

1. 允许 `http://` 或 `https://`
2. 允许空值
3. 不做联网探测

非法时返回：

- `company_website_invalid`

### 10.3 数据库并发

两个职位同时创建同名公司时：

1. 依赖 `normalized_name` 唯一约束
2. service 层捕获唯一冲突后重新查询已存在公司并复用

## 11. Observability And Audit Requirements

首版不新增独立审计表，但要补最小可观测性：

1. 标准化写入公司时，在 `job.job_metadata` 记录：
   - `company_id`
   - `company_auto_created`: `true/false`
2. 运营更新公司时，在 `company_metadata` 更新：
   - `last_enriched_from: operator_update`
3. 若仓库已有日志工具，记录：
   - 公司自动创建
   - 公司资料更新

## 12. Test Plan

### 12.1 单元测试

1. `normalize_company_name` 与公司归一化辅助函数测试
2. `get_or_create_company_by_name()` 测试
3. `derive_company_data_quality()` 测试
4. `update_company()` 输入校验测试

### 12.2 服务测试

1. 标准职位入库时，已有同名 `Company` 会被复用
2. 标准职位入库时，不存在同名 `Company` 会自动创建
3. 自动创建的 `Company.data_quality == incomplete`
4. 运营更新 `website` 与 `size` 后，`Company.data_quality == normal`
5. 清空 `website` 后，`Company.data_quality` 回退为 `incomplete`

### 12.3 API 测试

1. `GET /dev/jobs/{job_id}` 返回 `company` 对象
2. `GET /dev/jobs/{job_id}` 在 `company_id` 为空时仍成功返回
3. `PATCH /dev/companies/{company_id}` 对非 operator 返回 403
4. `PATCH /dev/companies/{company_id}` 可更新官网和规模

### 12.4 回归测试

1. `GET /dev/jobs` 列表接口行为不回归
2. 现有 `create_enterprise_account()` 继续可创建或复用公司

## 13. Implementation Checklist

1. 为 `Company` 和 `Job` 补全 ORM relationship。
2. 在公司服务层实现：
   - 公司名归一化
   - 查找或创建公司
   - 数据质量判定
   - 运营更新逻辑
3. 在 `standardize_raw_job()` 中接入公司自动关联 / 创建。
4. 在 `jobs` router 中新增职位详情接口。
5. 新增公司详情与编辑接口。
6. 补充 dev 风格 operator 校验路径。
7. 编写覆盖标准化、公司编辑、详情接口的测试。

## 14. Remaining Risks

1. 公司名归一化仍是最小策略。
   首版主要解决“能建立基础记录”，不能彻底解决“法人主体归并”。
2. `Company.data_quality` 复用 `JobQualityStatus` 语义不够优雅。
   但为避免扩大改动面，首版保留复用，后续如推荐解释复杂化可拆专用枚举。
3. 本次新增的职位详情接口是 dev 版最小实现。
   后续 `ISS-012` 可能会重构成正式职位详情 API，需要注意避免接口重复发散。
