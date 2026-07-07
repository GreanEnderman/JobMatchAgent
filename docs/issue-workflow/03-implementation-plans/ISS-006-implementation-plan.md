# ISS-006 Implementation Plan：实现 RawJob 原始职位存储与追溯

## 1. Issue 信息

- Issue ID：`ISS-006`
- 标题：实现 `RawJob` 原始职位存储与追溯
- 依据 brief：`docs/issue-workflow/01-issue-briefs/ISS-006-brief.md`
- 依据设计：`docs/issue-workflow/02-technical-designs/ISS-006-technical-design.md`

## 2. 实施目标摘要

在不扩大到对象存储、解析链路和运营后台页面的前提下，完成一个可复用的 `RawJob` 存储与追溯基础层。实现顺序以“先抽离 `RawJob` 服务和测试，再接入采集复用，再补最小查询 API 与追溯验证”为主。

最终交付应满足：

1. `RawJob` 存储规则不再内嵌在 `crawling.py` 私有 helper 中。
2. 系统支持按来源查询 `RawJob`。
3. 系统支持查看单条 `RawJob` 的原始文本摘要与来源信息。
4. 标准职位到 `RawJob`、`RawJob` 到 `JobSource` 的追溯路径被测试锁定。

## 3. 可能变更的文件或模块

后端代码：

1. `backend/app/jobs/crawling.py`
2. `backend/app/jobs/router.py`
3. 新增 `backend/app/jobs/raw_jobs.py`

后端测试：

1. 新增 `backend/tests/test_raw_job_services.py`
2. 新增 `backend/tests/test_raw_job_api.py`
3. `backend/tests/test_job_crawling_service.py`
4. 可能新增 `backend/tests/test_models_metadata.py` 或单独追溯测试文件

样例与夹具：

1. `backend/tests/fixtures/loader.py`

说明：

1. 当前 `RawJob` 字段基本够用，默认不改 `backend/app/models/jobs.py`。
2. 当前迁移 `0001_create_core_schema.py` 直接走 `Base.metadata.create_all()`，因此只要不改模型，本 issue 默认不动 migration。

## 4. 构建顺序

### 4.1 第一阶段：先锁定 `RawJob` 服务规则

先补 service 层测试，明确以下规则：

1. 同一 `(source_id, source_url)` 首次写入时创建 `RawJob`。
2. 同一 `(source_id, source_url)` 再次写入时更新已有 `RawJob`。
3. 查询接口支持按 `source_id` 过滤。
4. 查询结果按 `fetched_at desc` 排序。
5. 读取单条不存在的 `RawJob` 时返回稳定错误。

原因：

1. 当前 `ISS-005` 已有 upsert 行为，但逻辑埋在 `crawling.py` 中。
2. 先把行为锁成独立测试，可以安全重构采集层而不回归。

### 4.2 第二阶段：提炼 `backend/app/jobs/raw_jobs.py`

在测试保护下新增 `raw_jobs.py`，收敛以下能力：

1. `RawJob` upsert。
2. `RawJob` 列表查询。
3. `RawJob` 单条详情查询。
4. `RawJob` 与 `JobSource` 的最小追溯读取。

建议函数：

1. `upsert_raw_job(...)`
2. `list_raw_jobs_by_source(session, source_id)`
3. `list_raw_jobs(session, source_id=None)`
4. `get_raw_job(session, raw_job_id)`

建议错误：

1. `RawJobServiceError("raw_job_not_found")`

### 4.3 第三阶段：让采集链路复用 `raw_jobs.py`

修改 `backend/app/jobs/crawling.py`：

1. 删除或内联现有 `_upsert_raw_job()`。
2. 改为调用 `raw_jobs.upsert_raw_job()`。
3. 保持原有任务事件、成功/失败计数、`last_run_at` / `last_error` 行为不变。

这一阶段必须重点避免：

1. 改动 `ISS-005` 的任务状态流转。
2. 改动 `RawJobFetchStatus` 的既有语义。
3. 改动 `snapshot_text`、`raw_payload` 的落库口径。

### 4.4 第四阶段：补最小查询 API

在 `backend/app/jobs/router.py` 增加：

1. `RawJobSummaryResponse`
2. `RawJobDetailResponse`
3. `GET /dev/raw-jobs`
4. `GET /dev/raw-jobs/{raw_job_id}`

序列化时返回：

1. `id`
2. `source_id`
3. `source_name`
4. `source_type`
5. `source_base_url` 或详情中返回
6. `source_url`
7. `raw_title`
8. `raw_company`
9. `raw_location`
10. `raw_description`
11. `raw_apply_method`
12. `raw_requirements`
13. `fetched_at`
14. `fetch_status`
15. `parse_status`
16. `snapshot_text`

明确不返回：

1. `raw_payload`

原因：

1. 先满足运营查看和追溯目标。
2. 避免暴露抓取实现细节，保持 `ISS-013` 可直接消费但不被 debug 字段污染。

### 4.5 第五阶段：补 API 测试与追溯测试

基于现有测试风格补充：

1. `TestClient + dependency override + monkeypatch` 的 API 测试。
2. `pilot_dataset` 或轻量 fixture 的追溯测试。

至少覆盖：

1. `GET /dev/raw-jobs` 返回列表。
2. `GET /dev/raw-jobs?source_id=...` 只返回指定来源。
3. `GET /dev/raw-jobs/{id}` 返回 `snapshot_text` 与来源摘要。
4. 不存在的 `raw_job_id` 返回 `404`。
5. `Job.primary_raw_job_id -> RawJob` 可追溯。
6. `RawJob.source_id -> JobSource` 可追溯。

## 5. 数据与迁移顺序

### 5.1 默认策略：不改 schema

当前模型已包含：

1. 原始标题、公司、地点、描述、投递方式。
2. 来源 ID、来源 URL、采集时间。
3. 快照文本摘要。
4. `fetch_status`、`parse_status`。
5. `Job` 与 `RawJob` 的追溯关系字段。

因此本期默认：

1. 不新增 Alembic migration。
2. 不修改 `RawJob` 表结构。

### 5.2 仅在下列情况才考虑改模型

只有当实现时发现以下任一问题，才重新评估改模型：

1. API 所需字段当前无法稳定表达。
2. 排序或按来源查询缺少必要索引且现有性能明显不够。
3. `snapshot_text` 语义不足以满足“原始文本摘要”目标。

若发生这种情况，必须单独控制 diff，不顺手扩到对象存储方案。

## 6. API 实现顺序

### 6.1 先补 service，再接 router

顺序要求：

1. 先完成 `raw_jobs.py`。
2. 先有 service 测试。
3. 再加 router 调用。
4. 最后补 API 测试。

原因：

1. 现有 `jobs/router.py` 主要是薄路由层，适合复用 service。
2. 这样能保证接口行为由服务层定义，而不是在路由里临时拼装查询。

### 6.2 列表接口策略

`GET /dev/raw-jobs`

1. 支持可选 `source_id`。
2. 返回倒序列表。
3. 首期不加分页。

说明：

1. 这是 MVP 范围内最小实现。
2. 如果数据量后续增大，再由 `ISS-013` 或后续 issue 增加分页与更多筛选。

### 6.3 详情接口策略

`GET /dev/raw-jobs/{raw_job_id}`

1. 返回单条 `RawJob` 全量业务字段。
2. 附带来源摘要。
3. 必须返回 `snapshot_text`。

## 7. 测试实现顺序

### 7.1 `backend/tests/test_raw_job_services.py`

优先新增，采用和现有 service 测试一致的 fake session 风格。

建议用例：

1. `test_upsert_raw_job_creates_new_record`
2. `test_upsert_raw_job_updates_existing_record`
3. `test_list_raw_jobs_by_source_filters_records`
4. `test_list_raw_jobs_orders_by_fetched_at_desc`
5. `test_get_raw_job_raises_not_found`

### 7.2 `backend/tests/test_job_crawling_service.py`

补充而非重写。

建议新增断言：

1. 创建 `RawJob` 时 `parse_status is PENDING`
2. 重复抓取更新后仍保留同一 `source_id`

### 7.3 `backend/tests/test_raw_job_api.py`

采用和 `test_job_source_api.py` 一样的测试风格。

建议用例：

1. `test_list_raw_jobs_dev_endpoint`
2. `test_list_raw_jobs_dev_endpoint_filters_by_source`
3. `test_get_raw_job_dev_endpoint_returns_snapshot_text`
4. `test_get_raw_job_dev_endpoint_returns_404_when_missing`

### 7.4 追溯链测试

优先复用 `pilot_dataset`。

建议新增轻量测试，覆盖：

1. 数据集中每个 `Job.primary_raw_job_id` 可对应到一个 `RawJob`
2. 对应 `RawJob.source_id` 能对应到一个 `JobSource`

如果已有测试文件不合适，可新建：

1. `backend/tests/test_raw_job_traceability.py`

## 8. 手工验证路径

1. 使用已有 fixture 或手动构造 2 个 `JobSource` 与多条 `RawJob`。
2. 调用 `GET /dev/raw-jobs`，确认返回倒序列表。
3. 调用 `GET /dev/raw-jobs?source_id=<id>`，确认只返回该来源记录。
4. 调用 `GET /dev/raw-jobs/{id}`，确认可看到：
   - `snapshot_text`
   - `fetch_status`
   - `parse_status`
   - 来源名称与来源类型
5. 从一条标准职位出发，确认 `primary_raw_job_id` 能定位到对应 `RawJob`。
6. 再从该 `RawJob` 确认其 `source_id` 对应到 `JobSource`。

## 9. 风险与控制点

1. `crawling.py` 当前已经稳定工作，重构时最大风险是把 `ISS-005` 的计数和状态更新改坏，所以必须先补 service 测试再改采集层。
2. `router.py` 目前集中承载 `JobSource` 路由，新增 `RawJob` 路由时要保持序列化函数清晰，避免继续堆成单文件杂糅逻辑。
3. 现有 API 测试多使用 monkeypatch，新增接口时应延续同样模式，避免为了本 issue 重构整体测试风格。
4. `raw_payload` 如果直接暴露，很容易把后续排查和运营查看混在一起，因此本期必须显式排除在主接口之外。

## 10. 建议执行清单

1. 先新增 `test_raw_job_services.py` 锁定 `RawJob` 存储和查询规则。
2. 新增 `backend/app/jobs/raw_jobs.py`，实现 `upsert`、列表、详情查询。
3. 修改 `backend/app/jobs/crawling.py`，复用新的 `upsert_raw_job()`。
4. 补 `test_job_crawling_service.py` 的状态和追溯断言。
5. 在 `backend/app/jobs/router.py` 增加 `RawJob` 列表与详情接口。
6. 新增 `test_raw_job_api.py`。
7. 增加或补充追溯链测试，锁定 `Job -> RawJob -> JobSource`。
8. 运行后端相关测试，确认 `ISS-005` 和 `ISS-006` 能力同时通过。
