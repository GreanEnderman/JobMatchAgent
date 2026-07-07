# ISS-006 Technical Design：实现 RawJob 原始职位存储与追溯

## 1. Issue 信息

- Issue ID：`ISS-006`
- 标题：实现 `RawJob` 原始职位存储与追溯
- 类型：Data model / foundation model
- 依赖：`ISS-005`
- 已批准范围：`docs/issue-workflow/01-issue-briefs/ISS-006-brief.md`

## 2. 已批准范围摘要

本 issue 要把当前仓库里“已经能写入 `RawJob`”的能力，收束成一个完整、可复用、可查询、可追溯的基础能力，覆盖以下目标：

1. 锁定 `RawJob` 首期必须保留的原始职位字段。
2. 保证 `RawJob -> JobSource` 的来源追溯路径稳定可读。
3. 保证 `Job -> RawJob` 的最小追溯路径清晰可用。
4. 提供按来源查询 `RawJob` 的后端能力。
5. 提供运营侧查看 `RawJob` 原始文本摘要的最小接口。
6. 为后续 `ISS-007`、`ISS-008`、`ISS-013` 提供统一的 `RawJob` 读写边界。

本 issue 不实现：

1. JD 解析逻辑。
2. 标准职位清洗与标准化流程。
3. 对象存储快照落盘。
4. 完整运营后台页面。

## 3. 受影响模块

后端：

- `backend/app/models/jobs.py`
- `backend/app/jobs/crawling.py`
- `backend/app/jobs/service.py`
- `backend/app/jobs/router.py`
- 新增 `backend/app/jobs/raw_jobs.py`
- 新增 `backend/tests/test_raw_job_services.py`
- 新增 `backend/tests/test_raw_job_api.py`
- 可能补充 `backend/tests/test_job_crawling_service.py`

相关数据与样例：

- `backend/tests/fixtures/loader.py`

说明：

1. `RawJob` 仍留在现有 `jobs` 边界内，不拆新 app。
2. 本 issue 的核心不是新建采集链路，而是从 `crawling.py` 中提炼 RawJob 存储/查询职责，并暴露最小可用读取接口。

## 4. 设计原则

1. 优先复用已有 schema，避免把本 issue 误做成二次建模。
2. 把 `RawJob` 的存储与查询从采集编排逻辑中解耦，避免后续继续在 `crawling.py` 内部复制逻辑。
3. 追溯链路优先满足“可读、可查、可测”，不提前引入复杂聚合或对象存储。
4. 运营可见性先通过后端最小接口完成，为 `ISS-013` 页面消费预留稳定数据形状。
5. 状态边界明确：`fetch_status` 归采集链路维护，`parse_status` 归解析/清洗链路推进。

## 5. 数据模型设计

## 5.1 现状评估

当前 `backend/app/models/jobs.py` 中，`RawJob` 已具备本 issue 大部分字段：

- `source_id`
- `raw_title`
- `raw_company`
- `raw_location`
- `raw_description`
- `raw_requirements`
- `raw_apply_method`
- `source_url`
- `fetched_at`
- `fetch_status`
- `parse_status`
- `raw_payload`
- `snapshot_text`
- `error_message`

同时还具备追溯关系：

- `RawJob.source -> JobSource`
- `Job.primary_raw_job_id -> RawJob`
- `JobRawJobLink.job_id <-> raw_job_id`

结论：

1. 本 issue 首选方案是不新增 `RawJob` 必填字段。
2. 首期不做 schema migration，除非实现时发现缺少索引或字段语义无法承载验收目标。

## 5.2 `RawJob` 首期必保留字段口径

首期明确以下字段为原始职位审计字段：

1. `raw_title`
2. `raw_company`
3. `raw_location`
4. `raw_description`
5. `raw_apply_method`
6. `source_url`
7. `fetched_at`
8. `source_id`
9. `snapshot_text`
10. `fetch_status`
11. `parse_status`

说明：

1. `raw_requirements` 继续保留，但不作为本 issue 验收的最小字段集合。
2. `raw_payload` 保留为抓取实现辅助字段，不作为运营查看主输出。
3. `error_message` 保留为异常和后续解析失败承载字段。

## 5.3 状态字段边界

### `fetch_status`

归 `ISS-005` 采集链路维护，首期允许值继续沿用现有枚举：

1. `fetched`
2. `failed`
3. `skipped`

### `parse_status`

归后续 `ISS-007` / `ISS-008` 推进，`ISS-006` 只要求：

1. 创建或更新 `RawJob` 时默认保持现有 `pending` 语义。
2. 查询与接口中明确返回该字段。
3. 不在本 issue 中引入新的状态流转逻辑。

## 5.4 快照字段策略

首期快照策略：

1. 继续使用 `snapshot_text` 保存原始 HTML 或正文提纯后的文本摘要。
2. 返回给运营侧时只暴露 `snapshot_text`，不直接暴露完整 `raw_payload`。
3. 后续若迁移到对象存储，再增加对象引用字段或外部存储路径字段。

建议实现约束：

1. `snapshot_text` 允许为空。
2. 若存在，API 默认按摘要字段原样返回，不在 service 层做智能截断。
3. 如后续页面需要截断展示，由页面层处理；接口保留完整文本摘要。

## 6. 后端架构设计

## 6.1 新增 `raw_jobs.py` 服务边界

新增 `backend/app/jobs/raw_jobs.py`，收口 `RawJob` 相关职责。

建议提供以下函数：

- `upsert_raw_job(...) -> RawJob`
- `list_raw_jobs_by_source(session: Session, source_id: UUID) -> list[RawJob]`
- `get_raw_job(session: Session, raw_job_id: UUID) -> RawJob`
- `get_raw_job_with_source(session: Session, raw_job_id: UUID) -> RawJob`
- `list_raw_jobs_for_operator(session: Session, source_id: UUID | None = None) -> list[RawJob]`

设计目标：

1. 把 `RawJob` upsert 从 `crawling.py` 中提炼出来。
2. 让采集、解析、运营查询、追溯读取使用同一套 RawJob 服务。

## 6.2 `crawling.py` 调整策略

当前 `backend/app/jobs/crawling.py` 内部 `_upsert_raw_job()` 负责：

1. 查重。
2. 创建或更新 `RawJob`。
3. 写回 `fetch_status`、`snapshot_text`、`raw_payload`。

本 issue 调整为：

1. `crawling.py` 保留采集编排职责。
2. `RawJob` 存储细节迁移到 `raw_jobs.py`。
3. `crawl_job_source()` 调用统一的 `upsert_raw_job()`。

好处：

1. 后续 `ISS-007` 不需要依赖 `crawling.py` 私有 helper。
2. 测试可以直接针对 `RawJob` 存储规则，而不是必须走完整采集流程。

## 6.3 与 `service.py` 的边界

`backend/app/jobs/service.py` 继续负责：

1. `JobSource` 管理。
2. `JobTargetSchool` 管理。
3. 来源是否允许采集的校验。

`backend/app/jobs/raw_jobs.py` 负责：

1. `RawJob` 存储。
2. `RawJob` 查询。
3. `RawJob` 追溯读取。

边界原则：

1. 不把 `RawJob` 查询继续塞回 `service.py`，避免 `JobSource` 与 `RawJob` 职责混杂。

## 7. 查询与追溯设计

## 7.1 `RawJob -> JobSource`

首期追溯要求：

1. 任一 `RawJob` 必须能读取到其 `source`。
2. 接口响应中至少能返回：
   - `source_id`
   - `source_name`
   - `source_type`
   - `source_base_url`

实现方式：

1. 通过 ORM relationship 直接读取 `raw_job.source`。
2. service 层可使用 `selectinload` 或等价预加载减少列表查询 N+1。

## 7.2 `Job -> RawJob`

首期追溯口径：

1. 默认主路径使用 `Job.primary_raw_job_id`。
2. 若后续存在多来源归并，继续保留 `JobRawJobLink` 作为扩展路径。

本 issue 需要做到：

1. 技术设计明确把 `primary_raw_job_id` 视为“最小可用主追溯路径”。
2. 测试验证 fixture 中的标准职位可追溯到对应 `RawJob`。
3. 不要求本 issue 新增 `Job` 查询 API，只要求后端读取路径明确且可测试。

## 7.3 按来源查询 `RawJob`

首期支持两种查询形态：

1. 严格按 `source_id` 过滤。
2. 可选按 `fetched_at` 倒序返回。

建议规则：

1. `list_raw_jobs_by_source()` 必须只返回指定来源数据。
2. 返回顺序按 `fetched_at desc, created_at desc`。
3. 不在本期加入全文检索、状态复合筛选、分页游标等复杂能力。

## 8. API 设计

## 8.1 新增 Schema

建议在 `backend/app/jobs/router.py` 内增加：

### `RawJobSummaryResponse`

```text
id: UUID
source_id: UUID
source_name: str
source_type: str
source_url: str
raw_title: str | None
raw_company: str | None
raw_location: str | None
fetched_at: str
fetch_status: str
parse_status: str
snapshot_text: str | None
```

### `RawJobDetailResponse`

在 `RawJobSummaryResponse` 基础上补充：

```text
raw_description: str | None
raw_apply_method: str | None
raw_requirements: str | None
source_base_url: str
```

说明：

1. 首期不返回 `raw_payload`，避免把抓取实现细节暴露给运营侧。
2. 若后续需要排查 selector 或 payload，可单独补充 debug 接口，而不是污染运营主接口。

## 8.2 新增路由

建议新增最小 dev/operator API：

- `GET /dev/raw-jobs`
- `GET /dev/raw-jobs/{raw_job_id}`

查询参数建议：

### `GET /dev/raw-jobs`

```text
source_id: UUID | None
```

行为：

1. `source_id` 存在时按来源过滤。
2. `source_id` 不存在时返回全部 `RawJob`。
3. 默认倒序返回，供运营和排查使用。

### `GET /dev/raw-jobs/{raw_job_id}`

行为：

1. 返回单条 `RawJob` 及其来源摘要。
2. 用于查看原始文本摘要与追溯详情。

## 8.3 与 `ISS-013` 的边界

本 issue 只提供数据接口，不做页面。

这样可以满足：

1. “运营方可查看 `RawJob` 原始文本摘要”的验收目标。
2. 避免与 `ISS-013` 的运营后台页面范围重叠。

## 9. 错误处理设计

新增 `RawJob` 服务错误码建议：

```text
raw_job_not_found
job_source_not_found
```

接口错误语义：

1. `raw_job_not_found` -> `404`
2. `job_source_not_found` -> `404`

说明：

1. 按来源查询时，如果 `source_id` 只是过滤条件，不要求先校验来源存在；可直接返回空列表。
2. 单条详情读取必须在找不到记录时返回 `404`。

## 10. Observability 与审计

本 issue 不新增新的 `task_run` / `task_event` 模型。

但需要保证：

1. `RawJob` 接口返回 `fetch_status` 与 `parse_status`，便于运营判断数据卡在哪个阶段。
2. `fetched_at` 与来源摘要可直接用于采集排查。
3. `snapshot_text` 作为首期人工审计入口可直接查看。

## 11. 测试计划

## 11.1 `backend/tests/test_raw_job_services.py`

覆盖：

1. `upsert_raw_job()` 首次创建 `RawJob`。
2. 同一 `(source_id, source_url)` 再次写入时更新已有 `RawJob`。
3. `list_raw_jobs_by_source()` 只返回指定来源。
4. 返回顺序按 `fetched_at` 倒序。
5. `get_raw_job()` 找不到时抛出 `raw_job_not_found`。

## 11.2 `backend/tests/test_raw_job_api.py`

覆盖：

1. `GET /dev/raw-jobs` 返回 `RawJob` 列表。
2. `GET /dev/raw-jobs?source_id=...` 只返回指定来源记录。
3. `GET /dev/raw-jobs/{id}` 返回详情和 `snapshot_text`。
4. 不存在的 `raw_job_id` 返回 `404`。

## 11.3 补充现有测试

### `backend/tests/test_job_crawling_service.py`

补充断言：

1. 采集成功创建 `RawJob` 后，`parse_status` 仍为 `pending`。
2. 更新已有 `RawJob` 时，仍保留追溯字段语义。

### `backend/tests/fixtures/loader.py`

利用现有 fixture 验证：

1. `Job.primary_raw_job_id -> RawJob`
2. `RawJob.source_id -> JobSource`

必要时可新增一个轻量测试文件，专门验证试点数据的追溯链。

## 12. 实施清单

1. 新增 `backend/app/jobs/raw_jobs.py`，提炼 `RawJob` upsert 与查询逻辑。
2. 修改 `backend/app/jobs/crawling.py`，复用新的 `upsert_raw_job()`。
3. 在 `backend/app/jobs/router.py` 新增 `RawJob` 列表和详情接口。
4. 增加 `RawJob` 响应 schema 与序列化函数。
5. 增加 `test_raw_job_services.py`。
6. 增加 `test_raw_job_api.py`。
7. 补充 `ISS-005` 相关测试的状态与追溯断言。

## 13. 剩余风险

1. 首期不返回 `raw_payload` 能保持接口干净，但如果后续排查 selector 问题频繁，可能需要单独 debug API。
2. 当前迁移是 `Base.metadata.create_all()` 直出模式，若后续真的改表，迁移影响面会比普通增量迁移更敏感。
3. `snapshot_text` 目前同时承担“原始文本摘要”和“可读审计文本”角色，后续若要保留完整 HTML，字段职责需要进一步拆分。
4. `Job.primary_raw_job_id` 与 `JobRawJobLink` 双路径并存，首期虽可接受，但后续多来源归并必须统一主追溯口径。

## 14. 下一步

进入 Step 3 Implementation Plan，重点拆解：

1. `RawJob` 服务抽取顺序。
2. `crawling.py` 的安全重构顺序。
3. 列表/详情 API 的实现顺序。
4. 追溯与按来源查询测试的落地顺序。
