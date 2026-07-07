# ISS-012 实现职位库列表、详情与基础筛选 API Technical Design

## 已批准范围摘要

基于已批准的 Step 1 brief，本次技术设计聚焦 M09 职位库与职位检索模块的最小可用查询契约，目标是在当前仓库已存在的 `jobs` 查询、状态维护和公司关联基础上，收敛出一套后续学生工作台与运营后台都能复用的职位库 API 边界。

本期范围包括：

1. 明确职位列表 API 和职位详情 API 的正式查询语义。
2. 支持 `city`、`industry`、`job_type`、实习 / 全职筛选。
3. 支持按 `publish_time`、`deadline` 排序。
4. 默认隐藏已下架职位，至少对学生可见职位库成立。
5. 返回 `Job`、`Company`、`source summary`。
6. 在现有 `limit` / `offset` 基础上补充稳定分页响应结构。

本期不包括：

1. 学生工作台或运营后台页面实现。
2. 全文搜索、关键词搜索和高级筛选。
3. 新鉴权体系。
4. 推荐排序、推荐解释和个性化候选筛选逻辑。
5. 重做 `ISS-009` 公司维护和 `ISS-011` 状态维护能力。

## 影响模块

后端模块：

1. `backend/app/jobs/job_queries.py`
2. `backend/app/jobs/router.py`
3. `backend/app/models/jobs.py`
4. `backend/app/models/companies.py`
5. `backend/app/jobs/__init__.py`

测试模块：

1. `backend/tests/test_job_queries.py`
2. `backend/tests/test_job_api.py`
3. 视实现情况新增 `backend/tests/test_job_library_api.py`

受复用但不作为主要改动目标的模块：

1. `backend/app/jobs/status_maintenance.py`
2. `backend/app/recommendations/candidates.py`

## 数据模型变更

本 issue 不新增数据库表，也不新增 migration。

理由：

1. 当前 `Job` 已包含本期筛选和排序所需核心字段：`city`、`industry`、`job_category`、`job_type`、`publish_time`、`deadline`、`status`。
2. 当前 `Job` 已通过 `company_id` 关联 `Company`，并通过 `source_mappings` / `source_url` 保留来源信息。
3. 当前 `ISS-011` 已把职位是否可见所需的状态维护边界落在 `Job.status` 上，本期直接消费即可。

本期只对“响应模型”和“查询层封装”做调整，不引入 schema 变更。

## API 变更

## 1. 路由策略

本期继续沿用现有 dev 风格 API 作为交付面，但把语义从“调试接口”收敛为“职位库查询契约”，避免未来学生端和运营端各自复制查询逻辑。

保留并增强以下路由：

1. `GET /dev/jobs`
2. `GET /dev/jobs/{job_id}`
3. `GET /dev/student-visible-jobs`

设计原则：

1. `/dev/jobs` 作为通用职位库列表查询入口，可供运营后台和开发调试复用。
2. `/dev/student-visible-jobs` 作为学生可见职位库入口，默认只返回可展示职位。
3. `/dev/jobs/{job_id}` 返回职位详情，并补充稳定的 `Company` 与 `source summary` 结构。

本期不新建 `/api/jobs` 或 `/student/jobs` 正式前缀，避免在未完善鉴权前产生双轨接口。

## 2. 列表 API 设计

### 2.1 `GET /dev/jobs`

用途：

1. 提供通用职位库列表查询。
2. 支持运营后台浏览职位库。
3. 支持后续 UI 调试和后端集成。

查询参数设计：

```text
city: str | None
industry: str | None
job_category: str | None
job_type: JobType | None
status: JobStatus | None
quality_status: JobQualityStatus | None
include_duplicates: bool = false
sort_by: "publish_time" | "deadline" | "created_at" = "publish_time"
sort_order: "asc" | "desc" = "desc"
only_active: bool = true
limit: int = 20
offset: int = 0
```

字段语义：

1. `job_type` 统一承载“实习 / 全职”筛选，不新增单独 `employment_type` 字段。
2. `job_category` 保留现有字段语义，表示岗位类别；虽然原 issue 文案写的是“岗位类型”，但结合仓库现状，本期将其解释为“岗位类别筛选能力由 `job_category` 承担，实习 / 全职由 `job_type` 承担”。
3. `industry` 直接使用 `Job.industry`。
4. `only_active=true` 时默认隐藏 `offline`、`closed`、`abnormal`、`pending_review`、`duplicate`。

默认过滤规则：

1. `duplicate_of_job_id is null`，除非显式 `include_duplicates=true`。
2. 当 `only_active=true` 时，仅返回 `recruiting` 和 `closing_soon`。
3. 当显式传入 `status` 时，`status` 优先于 `only_active`，用于运营或调试场景查看特定状态。

排序规则：

1. `sort_by=publish_time` 时，按 `publish_time` 排序，空值回退到 `created_at`。
2. `sort_by=deadline` 时，按 `deadline` 排序。
3. `sort_by=created_at` 保留兼容路径。
4. `sort_order` 控制升降序。

空值策略：

1. `publish_time` 为空时，排序使用 `created_at` 兜底。
2. `deadline` 为空时，统一排在结果尾部，不因数据库默认空值行为产生不稳定顺序。

返回结构从“纯数组”调整为分页对象：

```text
JobListPageResponse
- items: list[JobSummaryResponse]
- total: int
- limit: int
- offset: int
- has_more: bool
```

理由：

1. 纯数组返回无法稳定支持后续学生工作台和运营后台分页。
2. 当前 `limit` / `offset` 已存在，只差总数与是否有下一页的契约。
3. `has_more` 可以减少前端自行推断下一页状态。

### 2.2 `GET /dev/student-visible-jobs`

用途：

1. 提供学生端只看“可投递 / 可展示”职位的列表入口。

查询参数：

```text
city: str | None
industry: str | None
job_category: str | None
job_type: JobType | None
sort_by: "publish_time" | "deadline" = "publish_time"
sort_order: "asc" | "desc" = "desc"
limit: int = 20
offset: int = 0
```

固定过滤规则：

1. 只返回 `recruiting` 和 `closing_soon`。
2. 永远排除重复职位。
3. 不暴露 `status`、`quality_status`、`include_duplicates` 这样的运营/调试参数。

返回结构同样使用 `JobListPageResponse`，保证列表 API 契约一致。

## 3. 详情 API 设计

### 3.1 `GET /dev/jobs/{job_id}`

用途：

1. 返回职位详情。
2. 作为后续学生工作台和运营后台详情页共用数据源。

返回结构：

```text
JobDetailResponse
- Job 基础字段
- company: CompanySummary | None
- source_summary: list[JobSourceSummaryResponse]
```

保留当前已有字段：

1. `title`
2. `company_name`
3. `city`
4. `district`
5. `industry`
6. `job_category`
7. `description`
8. `requirements`
9. `skills`
10. `education_requirement`
11. `major_requirement`
12. `salary_min`
13. `salary_max`
14. `salary_text`
15. `job_type`
16. `publish_time`
17. `deadline`
18. `apply_method`
19. `source_type`
20. `source_url`
21. `status`
22. `quality_status`

新增或收敛字段设计：

1. `company` 继续复用 `CompanySummary`。
2. 新增 `source_summary`，对 `source_mappings` 做面向消费端的摘要化表达。
3. 保留当前 `source_mappings` 原始明细仅在调试需要时考虑，默认响应不再把“去重映射审查信息”暴露给普通消费端。

`source_summary` 结构建议：

```text
JobSourceSummaryResponse
- source_id: UUID
- source_type: str
- source_url: str
- is_primary_source: bool
- is_active: bool
```

这样可以满足 “API 返回 Job、Company、source summary” 的需求，同时避免把 `dedup_review_id`、`mapping_type` 等内部治理细节暴露为稳定前端契约。

详情可见性规则：

1. 若该职位存在且调用的是通用 `/dev/jobs/{job_id}`，允许查看所有状态职位详情，用于运营和调试。
2. 学生端若后续复用该详情接口，则应由外层学生路由或查询层额外限制不可见职位；本期先不在详情通用接口上强制 404。

## 前端变更

本期不直接实现前端页面。

但为了保证后续消费顺畅，接口设计需要满足：

1. 列表接口一次返回卡片所需字段，无需前端二次拼接公司信息。
2. 详情接口一次返回职位主体、公司信息和来源摘要。
3. 分页元信息明确，前端无需猜测是否还有下一页。

## 异步任务变更

本 issue 不新增异步任务。

与异步能力的边界关系如下：

1. 职位状态由 `ISS-011` 的状态维护任务负责更新。
2. 本期列表和详情查询直接消费 `Job.status` 最新值。
3. 本期不新增“列表缓存刷新”“搜索索引同步”等后台任务。

## AI 能力变更

本 issue 不新增 AI 能力。

本期只消费：

1. `ISS-008` 产出的标准化字段。
2. `ISS-009` 产出的公司信息。
3. `ISS-011` 产出的状态字段。

## 权限与状态流转

### 1. 权限边界

本期不引入新的鉴权中间件。

调用边界约定：

1. `/dev/jobs` 和 `/dev/jobs/{job_id}` 可作为通用查询入口。
2. `/dev/student-visible-jobs` 作为学生端可见范围入口，查询层直接限制只返回可展示职位。

后续若接入正式鉴权：

1. 学生端应绑定到 `student-visible` 查询边界。
2. 运营端可访问通用 `jobs` 查询并查看更多状态。

### 2. 状态消费规则

本期统一把“职位是否出现在列表中”的判断落在查询层，不让调用方重复判断。

学生可见规则：

1. `recruiting`
2. `closing_soon`

学生不可见规则：

1. `closed`
2. `offline`
3. `abnormal`
4. `pending_review`
5. `duplicate`

通用职位库列表默认规则：

1. 默认 `only_active=true`，因此默认也只显示 `recruiting` 和 `closing_soon`。
2. 运营或调试场景可以通过 `status` 或 `only_active=false` 查看其他状态。

## 错误处理

### 1. 列表查询

错误处理原则：

1. 非法 `sort_by` 或 `sort_order` 由 FastAPI 参数校验直接返回 422。
2. 非法枚举筛选值由 FastAPI 参数校验直接返回 422。
3. `limit` 设置上限，建议最大 `100`，避免一次性拉取过多数据。

### 2. 详情查询

1. 职位不存在时返回 `404 job_not_found`。
2. 详情接口不因 `company` 缺失或来源映射为空而报错。
3. `source_summary` 允许为空数组。

## 可观测性与审计

本 issue 不新增新的审计表或任务日志。

本期保持轻量：

1. 查询接口不写审计日志。
2. 职位可见性和排序依据完全由数据库字段决定，方便通过现有数据直接排查。
3. 若后续运营页需要记录“谁查了什么条件”，应在独立 issue 中新增访问日志能力，而不在本期扩 scope。

## 测试计划

### 1. 查询层测试

更新 `backend/tests/test_job_queries.py`，补充：

1. 按 `industry` 过滤。
2. 按 `job_type` 过滤“实习 / 全职”。
3. `only_active=true` 时只返回 `recruiting` 和 `closing_soon`。
4. `status` 显式传值时可查询指定状态。
5. 学生可见查询不会返回 `offline`、`closed`、`abnormal`。
6. 排序参数按 `publish_time` 与 `deadline` 生效。

### 2. API 测试

更新 `backend/tests/test_job_api.py`，补充：

1. `/dev/jobs` 返回分页对象而不是纯数组。
2. `/dev/jobs` 能透传 `industry`、`job_type`、`sort_by`、`sort_order`、`only_active`。
3. `/dev/student-visible-jobs` 返回分页对象。
4. `/dev/jobs/{job_id}` 返回 `company` 与 `source_summary`。
5. `/dev/jobs/{job_id}` 在无公司信息时仍返回成功。
6. `/dev/jobs/{job_id}` 不存在时返回 `404 job_not_found`。

### 3. 回归测试

确保以下行为不回退：

1. `ISS-011` 的学生可见状态过滤语义仍然成立。
2. 现有公司详情序列化不丢字段。
3. 推荐候选过滤仍然以 `Job.status` 为主，不受本期列表接口改动影响。

## 实现清单

1. 在 `job_queries.py` 中扩展 `list_jobs()`，支持 `industry`、`sort_by`、`sort_order`、`only_active` 和总数查询。
2. 在 `job_queries.py` 中扩展 `list_student_visible_jobs()`，支持 `industry`、`job_category`、`job_type`、排序和总数查询。
3. 在 `router.py` 中新增分页响应模型 `JobListPageResponse`。
4. 在 `router.py` 中把 `/dev/jobs` 和 `/dev/student-visible-jobs` 改为返回分页对象。
5. 在 `router.py` 中新增 `JobSourceSummaryResponse` 并把详情接口响应收敛为 `source_summary`。
6. 在 `router.py` 中补充列表参数校验与默认值。
7. 在测试中补齐过滤、排序、分页和详情结构断言。

## 剩余风险

1. 当前 issue 文案中的“岗位类型”与仓库现有 `job_category` / `job_type` 两套字段语义容易混淆。本设计已明确用 `job_category` 表示岗位类别、用 `job_type` 表示实习 / 全职，但后续产品文档需要同步一致。
2. 将列表响应从纯数组调整为分页对象会影响现有 dev 接口调用方；虽然这是正确方向，但 Step 3 实现时需要同步更新已有测试，并确认仓库内无其他隐式调用依赖旧结构。
3. `publish_time` 和 `deadline` 的空值排序策略需要在实现层用显式 SQLAlchemy 表达，不能依赖数据库默认行为，否则 PostgreSQL 与测试替身的结果可能不一致。
4. 当前详情接口已经暴露 `source_mappings` 和 `duplicate_reasons`，本期若改为消费导向的 `source_summary`，需要谨慎处理兼容性，避免误伤现有调试用途；实现时可考虑保留内部字段但不在正式响应模型中承诺。
