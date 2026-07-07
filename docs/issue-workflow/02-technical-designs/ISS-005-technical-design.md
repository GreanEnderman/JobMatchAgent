# ISS-005 Technical Design：实现原始职位采集任务
## 1. Issue 信息

- Issue ID：`ISS-005`
- 标题：实现原始职位采集任务
- 类型：Data pipeline / async task
- 依赖：`ISS-004`、`ISS-033`
- 已批准范围：`docs/issue-workflow/01-issue-briefs/ISS-005-brief.md`

## 2. 已批准范围摘要

本 issue 需要把已启用的 `JobSource` 转化为可执行的原始职位采集任务，覆盖以下能力：

1. 手动触发单个来源采集。
2. 基于 `Redis + RQ` 建立任务派发与执行入口。
3. 支持 `httpx` 抓取静态页面。
4. 支持 `Playwright` 抓取动态页面。
5. 支持“列表页 -> 详情页 -> RawJob 持久化”的最小采集链路。
6. 只产出 `RawJob`，不写入标准职位表 `Job`。
7. 失败时通过 `task_runs`、`task_events`、`JobSource.last_error` 暴露错误原因。

本 issue 不实现定时调度器、登录态来源、JD 解析、清洗、去重归并、标准职位入库或运营后台详情页。

## 3. 受影响模块

后端：

- `backend/app/jobs/service.py`
- `backend/app/jobs/router.py`
- 新增 `backend/app/jobs/crawling.py`
- 新增 `backend/app/jobs/queue.py`
- 新增 `backend/app/jobs/fetchers.py`
- 新增 `backend/app/jobs/parsers.py`
- `backend/app/tasks/service.py`
- `backend/app/models/jobs.py`
- `backend/app/models/enums.py`
- `backend/pyproject.toml`
- 新增 `backend/tests/test_job_crawling_service.py`
- 新增 `backend/tests/test_job_crawling_api.py`
- 新增 `backend/tests/test_job_fetchers.py`

说明：

1. 采集能力继续放在现有 `jobs` 边界内，不新拆独立 app。
2. `ISS-033` 的任务状态服务已经存在，本 issue 只消费，不重复造一套任务观测模型。

## 4. 设计原则

1. 先锁定“单来源手动采集”最小闭环，不把 issue 扩张成通用爬虫平台。
2. 复用 `ISS-004` 提供的 active-source 查询约束，采集层不得直接绕过服务层筛选来源。
3. 任务调度、页面抓取、链接提取、详情抓取、RawJob 持久化各自分层，避免后续规则扩展时逻辑缠绕。
4. 静态抓取和动态抓取共享同一任务状态与持久化流程，只在 fetch/render 阶段分叉。
5. 失败时优先记录结构化摘要，不依赖长文本日志。
6. 不引入需要登录、验证码、浏览器持久态或绕过限制的实现。

## 5. 数据模型变化

## 5.1 复用现有模型

复用现有 `JobSource`：

- `status`
- `last_run_at`
- `last_error`
- `source_metadata`

复用现有 `RawJob`：

- `source_id`
- `raw_title`
- `raw_description`
- `source_url`
- `fetched_at`
- `fetch_status`
- `parse_status`
- `raw_payload`
- `snapshot_text`
- `error_message`

复用现有唯一约束：

- `uq_raw_jobs_source_url`

本 issue 默认不新增 migration，不修改 `RawJob` 表结构。

## 5.2 `source_metadata` 的首期承载策略

为避免本 issue 演变成复杂规则系统，首版把最小抓取规则放入 `JobSource.source_metadata`，由运营创建来源时直接携带或后续通过 `ISS-004` 编辑能力补录。

建议首期约定以下结构：

```json
{
  "fetch_mode": "http",
  "list_url": "https://example.com/jobs",
  "job_link_pattern": "/jobs/",
  "list_item_selector": ".job-item a",
  "title_selector": "h1",
  "description_selector": ".job-description",
  "snapshot_selector": "main"
}
```

字段约束：

1. `fetch_mode` 仅允许 `http` 或 `playwright`。
2. `list_url` 未提供时回退到 `base_url`。
3. `job_link_pattern` 用于首期轻量过滤链接范围。
4. 选择器字段是首期最小规则能力，不扩展到脚本执行、自定义表达式或登录流程。

说明：

1. 这里不要求 `ISS-004` 立即提供完整可视化 metadata 表单。
2. 技术实现应允许 metadata 缺省时给出明确 `configuration_error`，而不是静默抓空。

## 5.3 重复抓取策略

`RawJob` 的 `(source_id, source_url)` 有唯一约束，首期策略如下：

1. 同一来源下同一 `source_url` 已存在时，不报任务失败。
2. 默认更新已有记录的：
   - `raw_title`
   - `raw_description`
   - `raw_company`
   - `raw_location`
   - `raw_requirements`
   - `raw_apply_method`
   - `fetched_at`
   - `fetch_status`
   - `raw_payload`
   - `snapshot_text`
   - `error_message`
3. 在任务输出摘要中记录：
   - `raw_jobs_created`
   - `raw_jobs_updated`
   - `raw_jobs_failed`

原因：

1. 采集任务天然会重复运行。
2. 直接跳过会丢失页面变化。
3. 直接失败会放大唯一约束的噪声，不利于手动重跑。

## 6. 枚举与状态设计

## 6.1 来源可采集约束

采集前必须满足：

1. `JobSource.status == active`
2. `source_type` 位于 `ALLOWED_JOB_SOURCE_TYPES`
3. `source_type != enterprise_direct`

实现要求：

1. 手动触发入口通过 `get_job_source()` 拿到来源后，必须再次校验状态。
2. 批量或队列侧若再次装载来源，也必须复用同一校验函数，避免“入队时可用、执行时已停用”的状态漂移。

## 6.2 `RawJobFetchStatus`

本 issue 的写入语义约定：

1. `fetched`：详情页抓取与持久化成功。
2. `failed`：详情页抓取失败，或页面结构异常导致当前职位无法产出最小必填字段。
3. `skipped`：链接不属于当前来源、重复链接被过滤、或不满足最小规则时被跳过。

## 6.3 `TaskRunStatus`

复用 `ISS-033`：

```text
queued -> running -> succeeded
queued -> running -> failed
queued -> running -> retrying -> running
```

本 issue 首期不实现复杂重试编排，但保留 `retrying` 兼容位。

## 7. 后端架构设计

## 7.1 模块拆分

建议新增以下文件：

### `backend/app/jobs/crawling.py`

负责采集服务层 orchestration：

- `enqueue_job_source_crawl(...)`
- `crawl_job_source(...)`
- `persist_raw_job(...)`
- `mark_job_source_crawl_success(...)`
- `mark_job_source_crawl_failure(...)`

### `backend/app/jobs/fetchers.py`

负责页面抓取：

- `fetch_html_with_httpx(...)`
- `fetch_html_with_playwright(...)`
- `resolve_fetch_mode(...)`

### `backend/app/jobs/parsers.py`

负责轻量 HTML 提取：

- `extract_job_links(...)`
- `extract_job_detail(...)`
- `normalize_source_url(...)`

### `backend/app/jobs/queue.py`

负责 `RQ` 队列适配：

- `get_rq_queue()`
- `enqueue_crawl_job_source(...)`
- `run_crawl_job_source(...)`

说明：

1. `queue.py` 只负责任务系统粘合，不承载业务逻辑。
2. `crawling.py` 负责把 `ISS-004` 和 `ISS-033` 连接起来。

## 7.2 手动触发 API

新增路由：

- `POST /dev/job-sources/{source_id}/crawl`

请求体：

```json
{
  "trigger_source": "manual"
}
```

响应：

```json
{
  "task_id": "rq-job-id",
  "task_run_id": "uuid",
  "status": "queued",
  "source_id": "uuid"
}
```

行为：

1. 校验来源存在且为 `active`。
2. 创建一条 `task_run`，`task_type = "job_crawl"`。
3. `related_entity_type = "job_source"`。
4. `related_entity_id = source_id`。
5. `trigger_source = manual`。
6. 通过 `RQ` 入队。
7. 返回已入队的任务信息。

错误语义：

- `404`：来源不存在。
- `400`：来源不是 `active`。
- `400`：metadata 缺失首期最小抓取配置。
- `503`：队列不可用。

## 7.3 采集服务主流程

`crawl_job_source(session, source_id, task_run_id)` 执行顺序：

1. 加载 `JobSource`。
2. 校验来源仍为 `active`。
3. `mark_task_running(task_run)`。
4. 记录 `task_event(stage="load_source")`。
5. 根据 `source_metadata.fetch_mode` 选择 `httpx` 或 `Playwright`。
6. 拉取列表页 HTML。
7. 记录 `task_event(stage="fetch_list")`。
8. 抽取职位详情链接。
9. 记录 `task_event(stage="extract_links")`。
10. 遍历每个详情链接抓取详情页。
11. 对每个详情链接提取最小字段并写入 `RawJob`。
12. 记录 `task_event(stage="persist_raw_jobs")`。
13. 汇总创建数、更新数、失败数、跳过数。
14. 更新 `JobSource.last_run_at`、清空 `last_error`。
15. `mark_task_succeeded(task_run, output_summary=...)`。

失败分支：

1. 任何来源级致命失败都会：
   - 更新 `JobSource.last_run_at`
   - 更新 `JobSource.last_error`
   - `mark_task_failed(task_run, error_reason=...)`
2. 单条职位详情失败不必让整次任务失败：
   - 记录 `task_event(stage="fetch_detail", status="failed")`
   - 单条计入 `raw_jobs_failed`
   - 继续后续链接
3. 只有在列表页无法获取、规则缺失、来源被停用、或整体无可执行路径时，整次任务标记 `failed`。

## 7.4 任务事件设计

单次采集建议使用以下阶段：

1. `load_source`
2. `fetch_list`
3. `extract_links`
4. `fetch_detail`
5. `extract_detail`
6. `persist_raw_jobs`
7. `finalize_source_status`

事件命名示例：

```text
event_type=load_source, stage=load_source
event_type=fetch_source_page, stage=fetch_list
event_type=extract_job_links, stage=extract_links
event_type=fetch_job_detail, stage=fetch_detail
event_type=extract_job_detail, stage=extract_detail
event_type=upsert_raw_job, stage=persist_raw_jobs
```

摘要字段建议：

1. `fetch_list`：
   - `fetch_mode`
   - `list_url`
2. `extract_links`：
   - `links_found`
   - `links_kept`
3. `persist_raw_jobs`：
   - `raw_jobs_created`
   - `raw_jobs_updated`
   - `raw_jobs_failed`
   - `raw_jobs_skipped`

## 7.5 `JobSource` 状态回写策略

成功：

1. `last_run_at = now`
2. `last_error = null`
3. 不强制把 `status` 改为 `active` 以外的其他值

整次失败：

1. `last_run_at = now`
2. `last_error = error_reason`
3. `status` 保持 `active`

说明：

1. 首期不把来源自动改成 `failed`，避免把“最近一次采集失败”与“运营停用/来源永久异常”混成一层状态。
2. `ISS-004` 的 `failed` 兼容值保留，但本 issue 不自动写入它。
3. 运营排障主要通过 `last_error` 和 `task_run` 查看失败原因。

## 8. 抓取实现设计

## 8.1 `httpx` 静态页面抓取

`fetch_html_with_httpx(url)` 约束：

1. 使用 `httpx.Client` 或 `httpx.get`。
2. 超时必须显式配置，建议：
   - `connect=5s`
   - `read=15s`
   - `write=5s`
   - `pool=5s`
3. 跟随有限重定向。
4. 设置明确 `User-Agent`。
5. 仅允许 `http` / `https`。

适用：

1. 公共静态职位列表页。
2. 不依赖前端渲染的详情页。

## 8.2 `Playwright` 动态页面抓取

`fetch_html_with_playwright(url)` 约束：

1. 使用 headless 模式。
2. 每个任务使用独立 browser context。
3. 页面超时建议：
   - `goto timeout = 20s`
   - `wait_for_load_state timeout = 10s`
4. 仅等待常规渲染完成，不额外执行登录、按钮连点、验证码处理。
5. 必须在 `finally` 中关闭 page/context/browser。

适用：

1. 列表内容由前端渲染输出。
2. 简单动态详情页。

非目标：

1. 登录流程。
2. 复杂多步交互。
3. 绕过限制。

## 8.3 详情提取规则

首期最小字段提取规则：

1. `raw_title`
   - 优先 `title_selector`
   - 兜底 `<title>`
2. `raw_description`
   - 优先 `description_selector`
   - 兜底 `snapshot_selector`
3. `snapshot_text`
   - 优先 `snapshot_selector`
   - 兜底整页主要文本
4. `source_url`
   - 详情页绝对 URL
5. `fetched_at`
   - 任务执行时间

允许为空但建议提取：

1. `raw_company`
2. `raw_location`
3. `raw_requirements`
4. `raw_apply_method`

最小成功条件：

1. `source_url` 非空
2. `raw_title` 或 `raw_description` 至少一个非空

否则按单条失败记录。

## 8.4 链接过滤

`extract_job_links()` 规则：

1. 从 `list_item_selector` 选择锚点。
2. 用 `urljoin(list_url, href)` 归一化绝对链接。
3. 只保留与 `base_url` 同 host 或满足 `job_link_pattern` 的链接。
4. 去重后返回。
5. 链接为空时，整次任务失败并记录 `no_job_links_found`。

## 9. 队列与运行时设计

## 9.1 `RQ` 接入

在 `backend/app/jobs/queue.py` 中：

1. 提供 Redis 连接构造。
2. 提供固定队列名，建议 `job-crawling`。
3. 入队函数只接受最小参数：
   - `source_id`
   - `task_run_id`
4. worker 入口负责重新创建数据库 session。

原因：

1. 避免把 ORM 对象跨进程序列化。
2. 保持任务重放与调试简单。

## 9.2 任务 ID 策略

建议：

1. `task_id` 使用 RQ job id。
2. `task_run.id` 作为数据库主键。
3. API 返回两者，便于队列与数据库双向追踪。

## 9.3 失败分类

`error_reason` 建议使用稳定错误码摘要：

```text
source_inactive
source_configuration_error
list_fetch_timeout
list_fetch_network_error
detail_fetch_timeout
detail_fetch_network_error
detail_parse_error
queue_unavailable
unexpected_error
```

并在 `output_summary` 或 `task_event.output_summary` 中补充：

- `failed_url`
- `failed_stage`
- `retryable`

## 10. API 设计

## 10.1 新增 Schema

### `JobSourceCrawlRequest`

```text
trigger_source: "manual" | None
```

默认 `manual`。

### `JobSourceCrawlResponse`

```text
task_id: str
task_run_id: UUID
status: str
source_id: UUID
```

## 10.2 路由落点

继续放在 `backend/app/jobs/router.py`，与 `JobSource` 管理入口同边界。

新增接口：

- `POST /dev/job-sources/{source_id}/crawl`

后续若需要“查看最近采集任务”再单独补：

- `GET /dev/job-sources/{source_id}/tasks`

本 issue 不提前扩展。

## 11. 测试计划

## 11.1 `backend/tests/test_job_crawling_service.py`

覆盖：

1. 只允许 `active` 来源入队。
2. 入队时创建 `task_run`。
3. `http` 模式列表页抓取成功后创建 `RawJob`。
4. `playwright` 模式列表页抓取成功后创建 `RawJob`。
5. 重复 `source_url` 时更新已有 `RawJob`。
6. 列表页无链接时任务失败并记录 `no_job_links_found`。
7. 单条详情失败不影响其他详情写入。
8. 整次任务失败时回写 `JobSource.last_error`。

## 11.2 `backend/tests/test_job_crawling_api.py`

覆盖：

1. `POST /dev/job-sources/{id}/crawl` 为 active 来源成功入队。
2. inactive 来源触发返回 `400`。
3. 不存在来源返回 `404`。
4. 队列异常返回 `503`。

## 11.3 `backend/tests/test_job_fetchers.py`

覆盖：

1. `httpx` 抓取显式带超时。
2. `fetch_mode=http` 走 HTTP fetcher。
3. `fetch_mode=playwright` 走 Playwright fetcher。
4. Playwright fetcher 在失败时仍关闭资源。

## 11.4 手工验证路径

1. 创建一个 `active` 的静态来源并填写最小 metadata。
2. 调用 `POST /dev/job-sources/{id}/crawl`。
3. 确认返回 `task_id` 与 `task_run_id`。
4. 执行 worker 后确认数据库新增 `RawJob`。
5. 确认 `raw_title`、`raw_description`、`source_url`、`fetched_at` 已落库。
6. 模拟详情页失败，确认 `task_runs.error_reason` 或对应 `task_event.error_reason` 可查看。
7. 确认 `JobSource.last_run_at` 更新，失败时 `last_error` 可查看。

## 12. 实施清单

1. 在 `backend/pyproject.toml` 把 `httpx` 从 dev 依赖提升为运行时依赖，并加入 `rq`、`redis`、`playwright`。
2. 新增 `jobs` 采集服务、抓取器、解析器、队列适配文件。
3. 在 `jobs/router.py` 新增手动触发 API。
4. 复用 `tasks/service.py` 接入 `task_run` 与 `task_event`。
5. 实现 `RawJob` upsert 逻辑与来源状态回写逻辑。
6. 补齐 service / API / fetcher 测试。
7. 运行后端测试、类型检查和 lint。

## 13. 剩余风险

1. `source_metadata` 承载首期规则虽然最轻量，但编辑体验较弱，后续需要 `ISS-013` 或新 issue 补更友好的运营配置面。
2. Playwright 运行依赖浏览器安装，环境准备成本高于纯 HTTP 抓取。
3. 不自动把来源标记为 `failed` 会让“最近一次失败”和“来源当前状态”分离，但这比过早耦合状态语义更稳妥。
4. 若首批来源页面结构差异过大，单一 selector 方案可能需要尽快演进为更丰富的规则模型。

## 14. 下一步

进入 Step 3 Implementation Plan，重点拆解：

1. 运行时依赖与队列接入顺序。
2. 采集服务、抓取器、解析器的实现顺序。
3. `task_run` / `task_event` 的验证顺序。
4. `RawJob` upsert 与失败回写的测试优先级。
