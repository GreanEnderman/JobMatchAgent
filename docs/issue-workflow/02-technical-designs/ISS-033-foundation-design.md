   # ISS-033 Foundation Design：建立日志、任务状态与 AI 调用审计

## 1. Issue 信息

- Issue ID：`ISS-033`
- 标题：建立日志、任务状态与 AI 调用审计
- 类型：Cross-cutting foundation
- 依赖：`ISS-001`、`ISS-002`
- 来源：
  - `docs/base/Issues.md`
  - `docs/base/Architecture.md`
  - `docs/base/TechSelection.md`
  - `docs/issue-workflow/02-technical-designs/ISS-001-bootstrap-decision.md`
  - `docs/issue-workflow/02-technical-designs/ISS-002-technical-design.md`

## 2. 设计目标

为后续采集、解析、推荐、提醒、审核链路建立统一的可观测底座，使系统在首期就具备以下能力：

1. 能追踪一次 API 请求或异步任务做了什么。
2. 能定位失败发生在哪个阶段、输入是什么摘要、错误原因是什么。
3. 能追踪 AI 调用的请求摘要、结果引用、耗时和失败原因，同时避免泄露敏感简历原文。
4. 能让推荐结果、审核操作和关键运营动作具备审计线索。

本 issue 聚焦“日志与审计底座”，不实现完整采集器、AI 解析器、推荐算法、提醒生成器或审核页面。

## 3. 当前基础与缺口

### 3.1 当前已有基础

1. `ISS-001` 已建立 FastAPI 工程、配置入口和 `/health`。
2. `ISS-002` 已建立核心业务表：`job_sources`、`raw_jobs`、`jobs`、`recommendations`、`notifications`、`job_feedback` 等。
3. `docs/base/TechSelection.md` 已明确“可观测优先”，要求采集失败、解析失败、推荐异常、审核结果可记录、可排查。

### 3.2 当前主要缺口

1. 没有统一的 API 请求日志中间件。
2. 没有异步任务主表，无法记录 `task_id`、`task_type`、状态流转和耗时。
3. 没有任务步骤日志，无法记录一次采集、解析或重算内部发生了什么。
4. 没有 AI 调用日志，无法对 `OpenAI Responses API` 调用做脱敏审计。
5. 没有推荐计算日志，无法追溯评分版本和本次输入摘要。
6. 没有运营审核操作日志，无法追溯是谁在什么时间做了什么关键变更。

## 4. 系统范围与受影响模块

### 4.1 后端模块

- `backend/app/core/`
- `backend/app/tasks/`
- `backend/app/models/`
- `backend/migrations/`
- `backend/tests/`

### 4.2 后续会消费本底座的业务模块

- `jobs/`：职位采集、RawJob 追溯、职位状态维护
- `recommendations/`：推荐候选筛选、排序、解释、重算
- `tasks/`：RQ 任务派发、执行、重试、失败恢复
- 后续 AI 能力函数：`parse_resume()`、`parse_jd()`、`generate_recommendation_explanation()`
- 后续运营审核链路：企业岗位审核、职位上下架、异常职位处理

## 5. 最小可交付范围

本 issue 的最小可交付范围限定为以下 6 类能力：

1. API 日志。
2. 异步任务状态主表。
3. 任务步骤日志。
4. AI 调用日志。
5. 推荐计算日志。
6. 审核操作日志。

不在本 issue 内实现：

1. 真实 RQ worker 任务执行逻辑。
2. 真实 OpenAI API 调用封装。
3. 推荐排序规则本身。
4. 审核页面和审核 API 全量业务流程。
5. 日志查询后台页面。
6. 外部可观测平台接入，如 ELK、Datadog、Sentry。

## 6. 设计原则

1. **结构化优先**：任务状态和审计信息必须入 PostgreSQL，不能只依赖控制台文本日志。
2. **摘要优先**：记录输入摘要、输出摘要、关联对象引用，不保存敏感原文全文。
3. **链路可追溯**：API 请求、异步任务、AI 调用、推荐结果、审核操作之间必须能串起来。
4. **业务解耦**：日志底座不承载采集、推荐或审核业务判断，只记录事实。
5. **可扩展**：先覆盖 MVP 1-2 所需链路，后续提醒和企业定向链路复用同一底座。

## 7. 数据模型设计

## 7.1 `task_runs`

用途：记录一次异步任务实例的主状态，作为采集、解析、推荐重算、提醒生成等任务的统一入口。

建议字段：

```text
id UUID PK
task_id VARCHAR(100) NOT NULL
task_type VARCHAR(80) NOT NULL
queue_name VARCHAR(80) NULL
trigger_source VARCHAR(80) NOT NULL
status VARCHAR(40) NOT NULL
input_summary JSONB NOT NULL DEFAULT '{}'
output_summary JSONB NOT NULL DEFAULT '{}'
error_reason TEXT NULL
retry_count INTEGER NOT NULL DEFAULT 0
started_at TIMESTAMPTZ NULL
finished_at TIMESTAMPTZ NULL
duration_ms INTEGER NULL
created_by_user_id UUID FK users.id NULL
related_entity_type VARCHAR(80) NULL
related_entity_id UUID NULL
correlation_id VARCHAR(100) NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

状态建议：

```text
queued
running
succeeded
failed
cancelled
retrying
```

说明：

1. `task_id` 保存外部队列系统任务 ID，如后续 RQ job id。
2. `task_type` 取值示例：`job_crawl`、`jd_parse`、`resume_parse`、`recommendation_rescore`、`notification_generate`。
3. `trigger_source` 取值示例：`api`、`scheduler`、`manual`、`event`.
4. `input_summary` 只记录摘要，例如 `source_id`、`raw_job_count`、`student_account_id`、`job_ids_count`。
5. `output_summary` 记录结果摘要，例如 `raw_jobs_created`、`jobs_updated`、`recommendations_upserted`。
6. `related_entity_type + related_entity_id` 用于把任务挂到 `job_sources`、`raw_jobs`、`student_accounts`、`jobs` 等对象上。

## 7.2 `task_events`

用途：记录任务内部步骤日志，解决“任务失败了，但不知道失败在 fetch、parse、persist 还是 explain”的问题。

建议字段：

```text
id UUID PK
task_run_id UUID FK task_runs.id NOT NULL
event_type VARCHAR(80) NOT NULL
stage VARCHAR(80) NOT NULL
status VARCHAR(40) NOT NULL
message TEXT NULL
input_summary JSONB NOT NULL DEFAULT '{}'
output_summary JSONB NOT NULL DEFAULT '{}'
error_reason TEXT NULL
duration_ms INTEGER NULL
sequence INTEGER NOT NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

事件示例：

1. 采集任务：`fetch_source_page`、`extract_job_links`、`persist_raw_jobs`
2. JD 解析任务：`load_raw_job`、`call_ai`、`validate_schema`、`persist_normalized_job`
3. 推荐重算任务：`load_profile`、`filter_candidates`、`score_jobs`、`persist_recommendations`
4. 提醒任务：`load_recent_recommendations`、`apply_threshold`、`persist_notifications`

## 7.3 `api_request_logs`

用途：记录关键 API 请求摘要，支持故障排查和操作关联。

建议字段：

```text
id UUID PK
request_id VARCHAR(100) NOT NULL
method VARCHAR(16) NOT NULL
path VARCHAR(255) NOT NULL
route_name VARCHAR(120) NULL
status_code INTEGER NOT NULL
actor_user_id UUID FK users.id NULL
actor_role VARCHAR(40) NULL
client_ip VARCHAR(64) NULL
user_agent TEXT NULL
request_summary JSONB NOT NULL DEFAULT '{}'
response_summary JSONB NOT NULL DEFAULT '{}'
error_reason TEXT NULL
duration_ms INTEGER NOT NULL
correlation_id VARCHAR(100) NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

说明：

1. `request_summary` 只记录白名单字段摘要，如 `source_id`、`job_id`、`student_account_id`、`page`、`page_size`。
2. 对简历上传、AI 调用入口等敏感请求，不记录正文全文或文件内容。
3. `request_id` 与 `correlation_id` 应能向下传递到 `task_runs`、`ai_call_logs`、`review_audit_logs`。

## 7.4 `ai_call_logs`

用途：记录一次 AI 能力函数调用的输入摘要、输出引用、模型、耗时、失败原因与结果关联对象。

建议字段：

```text
id UUID PK
task_run_id UUID FK task_runs.id NULL
request_id VARCHAR(100) NULL
capability_name VARCHAR(80) NOT NULL
provider VARCHAR(40) NOT NULL
model VARCHAR(80) NOT NULL
status VARCHAR(40) NOT NULL
input_summary JSONB NOT NULL DEFAULT '{}'
prompt_summary TEXT NULL
output_summary JSONB NOT NULL DEFAULT '{}'
result_entity_type VARCHAR(80) NULL
result_entity_id UUID NULL
error_reason TEXT NULL
token_usage_input INTEGER NULL
token_usage_output INTEGER NULL
duration_ms INTEGER NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

能力示例：

```text
resume_parse
jd_parse
recommendation_explanation
```

脱敏规则：

1. 不记录完整简历原文。
2. `input_summary` 记录字段统计和摘要，如：
   - `resume_chars`
   - `resume_sections`
   - `has_projects`
   - `has_internships`
   - `raw_job_id`
3. `prompt_summary` 只记录模板名、任务类型、输入长度、版本号，不记录完整 prompt。
4. `output_summary` 记录结构化字段数量、置信度摘要、结果对象引用，不记录敏感长文本全文。
5. `result_entity_type + result_entity_id` 指向 `raw_jobs`、`student_profiles`、`recommendations` 等结果对象。

## 7.5 `recommendation_run_logs`

用途：记录一次推荐计算批次或一次单学生重算的关键摘要，补足 `recommendations` 表只保存最终结果、不保存“这次怎么算出来”的缺口。

建议字段：

```text
id UUID PK
task_run_id UUID FK task_runs.id NULL
student_account_id UUID FK student_accounts.id NULL
student_profile_id UUID FK student_profiles.id NULL
scoring_version VARCHAR(80) NOT NULL
explanation_version VARCHAR(80) NULL
candidate_count INTEGER NOT NULL DEFAULT 0
recommended_count INTEGER NOT NULL DEFAULT 0
high_match_count INTEGER NOT NULL DEFAULT 0
input_summary JSONB NOT NULL DEFAULT '{}'
output_summary JSONB NOT NULL DEFAULT '{}'
error_reason TEXT NULL
duration_ms INTEGER NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

说明：

1. `recommendations` 表继续保存每条推荐结果。
2. `recommendation_run_logs` 保存一次批次计算的上下文摘要，例如：
   - 候选总数
   - 排除原因计数
   - 使用的评分版本
   - 是否调用解释生成
3. 这张表是 `ISS-021`、`ISS-022`、`ISS-023` 的审计基础。

## 7.6 `review_audit_logs`

用途：记录运营关键操作和审核操作，满足“谁在什么时间对什么对象做了什么”的追溯需求。

建议字段：

```text
id UUID PK
actor_user_id UUID FK users.id NOT NULL
actor_role VARCHAR(40) NOT NULL
action_type VARCHAR(80) NOT NULL
target_entity_type VARCHAR(80) NOT NULL
target_entity_id UUID NOT NULL
before_summary JSONB NOT NULL DEFAULT '{}'
after_summary JSONB NOT NULL DEFAULT '{}'
reason TEXT NULL
request_id VARCHAR(100) NULL
correlation_id VARCHAR(100) NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

操作示例：

```text
approve_enterprise_job
reject_enterprise_job
offline_job
reactivate_job_source
disable_job_source
merge_duplicate_job
mark_job_abnormal
```

说明：

1. `before_summary` 和 `after_summary` 只记录关键变更字段。
2. 审核备注、驳回原因可进入 `reason`。
3. `review_audit_logs` 不替代业务表状态字段，只记录审计事实。

## 8. 关联关系设计

核心关联链路建议如下：

```text
api_request_logs.request_id
    -> task_runs.correlation_id / request_id
    -> task_events.task_run_id
    -> ai_call_logs.task_run_id / request_id
    -> recommendation_run_logs.task_run_id
    -> review_audit_logs.request_id
```

业务对象关联建议：

1. 采集任务主要挂到 `job_sources`、`raw_jobs`。
2. 简历解析任务主要挂到 `student_accounts`、`student_profiles`。
3. 推荐重算任务主要挂到 `student_accounts`、`recommendations`。
4. 审核日志主要挂到 `jobs`、`job_sources`、后续企业岗位对象。

## 9. API 与运行时设计

## 9.1 API 日志中间件

建议在 `backend/app/core/` 下新增请求日志中间件，职责仅限：

1. 生成 `request_id`。
2. 记录请求开始时间和结束时间。
3. 抽取白名单请求摘要。
4. 捕获未处理异常摘要。
5. 将 `request_id` 写入响应头，便于前后端联调和任务串联。

不在中间件中做：

1. 持久化完整请求体。
2. 读取上传文件全文。
3. 写入复杂业务判断。

## 9.2 任务状态服务

建议在 `backend/app/tasks/` 下建立统一服务接口，供后续任务复用：

```text
create_task_run()
mark_task_running()
append_task_event()
mark_task_succeeded()
mark_task_failed()
```

本 issue 实现统一状态更新接口，不要求真实接入 RQ 执行器。

## 9.3 AI 日志服务

建议封装统一记录入口：

```text
log_ai_call_started()
log_ai_call_succeeded()
log_ai_call_failed()
```

后续 `resume_parse`、`jd_parse`、`recommendation_explanation` 不应各自重复拼装日志格式。

## 9.4 审计日志服务

建议提供：

```text
write_review_audit_log()
```

后续审核 API、运营管理 API 统一复用。

## 10. 状态流转与错误处理

### 10.1 任务状态流转

```text
queued -> running -> succeeded
queued -> running -> failed
queued -> running -> retrying -> running
queued -> cancelled
```

要求：

1. `started_at` 在进入 `running` 时写入。
2. `finished_at` 和 `duration_ms` 在终态写入。
3. `error_reason` 只在失败或取消时写入。

### 10.2 错误分类建议

`error_reason` 摘要建议带分类，不只存一整段异常文本：

```text
network_error
validation_error
provider_error
timeout
permission_denied
unexpected_error
```

同时可在 JSON 摘要中保留：

```text
error_code
error_stage
retryable
```

## 11. 脱敏与安全要求

1. 不记录简历全文、原始附件内容、完整 prompt、完整 AI 输出长文。
2. 不记录 `OPENAI_API_KEY`、数据库连接串、认证 token。
3. 不在 `api_request_logs` 中记录敏感 headers。
4. 仅允许白名单摘要字段进入 `request_summary`、`input_summary`、`output_summary`。
5. 对 `review_audit_logs` 的 `before_summary` / `after_summary`，避免把完整 JD 正文或完整简历文本塞进去。

## 12. 迁移与落地顺序

建议 rollout 顺序：

1. 新增模型与 Alembic migration。
2. 新增 API 日志中间件和 `request_id` 传递。
3. 在 `tasks/` 建统一任务状态服务。
4. 在 AI 服务层预留统一 AI 日志入口。
5. 在推荐服务层预留推荐批次日志入口。
6. 在运营审核入口接入审计日志。

原因：

1. 先建表，保证后续接入点有结构化落点。
2. API 日志和 `request_id` 最先进入，便于后面串联异步任务。
3. 采集、解析、推荐、审核可按后续 issue 逐步消费，不需要一次性全部实现。

## 13. 后续 issue 消费方式

### 13.1 `ISS-005` 原始职位采集任务

消费方式：

1. 每次采集创建一个 `task_run`。
2. 每个采集阶段写 `task_event`。
3. 采集失败时在 `task_runs.error_reason` 和最后一个 `task_event` 中记录摘要。

### 13.2 `ISS-007` JD 解析

消费方式：

1. 解析任务创建 `task_run`。
2. AI 调用写 `ai_call_logs`。
3. 解析结果与 `raw_jobs` / `jobs` 关联。

### 13.3 `ISS-021` / `ISS-022` / `ISS-023` 推荐链路

消费方式：

1. 推荐重算任务写 `task_runs`。
2. 推荐批次写 `recommendation_run_logs`。
3. AI 解释生成写 `ai_call_logs`。
4. 最终推荐结果继续落到 `recommendations`，其中 `scoring_version` 必填。

### 13.4 `ISS-028` 提醒生成

消费方式：

1. 提醒生成任务复用 `task_runs` / `task_events`。
2. 生成结果在 `output_summary` 中记录 `notifications_created`、`students_affected`。

### 13.5 `ISS-031` 企业岗位审核

消费方式：

1. 审核 API 请求进入 `api_request_logs`。
2. 审核动作写 `review_audit_logs`。
3. 审核结果变更继续写业务表状态字段。

## 14. 测试与验证策略

### 14.1 模型与迁移测试

建议新增：

```text
backend/tests/test_audit_models_metadata.py
backend/tests/test_audit_migration.py
```

覆盖：

1. 六张基础日志/审计表存在。
2. 关键外键存在。
3. `task_runs`、`ai_call_logs`、`review_audit_logs` 关键索引存在。

### 14.2 单元测试

建议覆盖：

1. API 日志中间件能生成 `request_id`。
2. 摘要提取器不会记录敏感字段。
3. 任务状态服务能完成 `queued -> running -> succeeded/failed` 状态流转。
4. AI 日志摘要构造器不会写入完整简历原文。

### 14.3 手动验证

后续实现完成后，至少验证：

1. 访问一个普通 API，数据库中有对应 `api_request_logs` 记录。
2. 手动创建一个模拟任务，能看到 `task_runs` 和 `task_events`。
3. 模拟一次 AI 调用失败，能看到 `ai_call_logs.error_reason`。
4. 模拟一次运营审核，能看到 `review_audit_logs` 记录操作者和时间。

## 15. 风险与边界

1. 首期如果把请求体全文一股脑写日志，会带来隐私和存储风险，因此必须先建立白名单摘要策略。
2. 如果只做文本控制台日志、不建结构化表，后续推荐异常和 AI 调用问题无法稳定排查。
3. 如果让每个业务模块自行定义日志字段，后续会出现字段不一致、链路串不起来的问题，因此必须建立统一服务入口。
4. 本 issue 先不接外部日志平台，避免基础 issue 被部署复杂度拖住。

## 16. 推荐下一步

本 issue 适合在批准后进入实现阶段，但建议严格限制为“底座能力”：

1. 先完成日志/审计模型、迁移和最小服务接口。
2. 只在现有 FastAPI 层接入 API 日志中间件。
3. 为后续 `ISS-005`、`ISS-007`、`ISS-021`、`ISS-023`、`ISS-031` 预留调用入口，不顺手实现这些 issue 的业务逻辑。
