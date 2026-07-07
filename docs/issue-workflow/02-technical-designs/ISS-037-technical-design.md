# ISS-037 实现候选来源发现任务 Technical Design

## 已批准范围摘要

`ISS-037` 的目标是在不接入真实搜索 API、LLM、浏览器渲染兜底和正式 `JobSource` 转化的前提下，实现一个最小可用的候选来源发现异步任务。任务基于 `seed_urls`、`keywords` 和轻量规则，从 seed 页面提取潜在招聘来源链接，完成 URL 归一化、域名提取、候选判定、去重入池，并把任务全过程写入 `task_runs` / `task_events`。

当前仓库已经具备以下可复用基础：

1. `backend/app/jobs/discovered_source_service.py`：候选来源入池、去重、状态流转。
2. `backend/app/jobs/discovered_source_helpers.py`：URL canonicalization 与 domain extraction。
3. `backend/app/tasks/service.py`：`task_runs` / `task_events` 统一写入能力。
4. `backend/app/jobs/crawling.py` 与 `backend/app/jobs/queue.py`：现有异步任务排队与 worker 执行编排模式。
5. `backend/app/models/jobs.py` 与 `backend/app/models/observability.py`：候选池与任务审计模型。

本设计应沿用这些边界，避免为 `ISS-037` 额外造一套任务框架。

## 影响模块

1. `backend/app/jobs/discovery.py`
   新增候选来源发现任务编排与执行入口，角色类似 `backend/app/jobs/crawling.py`。
2. `backend/app/jobs/discovery_queue.py`
   新增 discovery 队列封装，角色类似 `backend/app/jobs/queue.py`。
3. `backend/app/jobs/discovery_parsers.py`
   新增 HTML 链接提取、链接过滤、标题读取、候选规则判定。
4. `backend/app/jobs/discovery_types.py`
   可选；若解析结果和统计摘要开始变复杂，可抽 dataclass，避免在 `discovery.py` 里堆 dict。
5. `backend/app/jobs/router.py`
   增加开发期 discovery 任务入口 API。
6. `backend/tests/test_source_discovery_service.py`
   新增 discovery 任务主流程测试。
7. `backend/tests/test_source_discovery_parsers.py`
   新增 HTML 提取、候选规则、链接过滤测试。
8. `backend/tests/fixtures/discovery/`
   新增 fixture HTML，覆盖成功、重复、单 seed 失败、无候选四类场景。

## 数据模型变更

本 issue 不新增数据库表，也不要求修改 `DiscoveredSourceCandidate` 主结构。复用 `ISS-036` 现有字段：

1. `url`
   保存 canonicalized 候选 URL。
2. `domain`
   通过统一 helper 提取。
3. `title`
   保存链接文本或目标页面标题的首版可得标题。
4. `discovery_method`
   首版使用固定枚举风格字符串，但先不新增 enum 表。
5. `discovery_query`
   保存触发来源的 query 上下文。
6. `source_type_guess`
   基于 URL/path/title/link text 规则推断。
7. `metadata`
   保存 discovery 过程扩展信息。

建议本 issue 统一 `candidate_metadata` 结构，避免后续 `ISS-038` / `ISS-039` 继续补洞：

```json
{
  "seed_url": "https://example.edu.cn/jobs",
  "anchor_text": "校园招聘",
  "page_title": "就业信息网",
  "matched_keywords": ["jobs", "校园招聘"],
  "link_origin": "same_domain",
  "path_depth": 2,
  "keyword_inputs": ["数据分析 实习", "校招 产品运营"]
}
```

其中：

1. `seed_url` 必填，标识候选来源从哪个 seed 页面扩散而来。
2. `anchor_text` / `page_title` 选填，作为后续审核证据。
3. `matched_keywords` 记录规则命中原因，便于运营理解来源为什么被判定为候选。
4. `link_origin` 用于区分 `same_domain`、`trusted_external`、`manual_seed`。
5. `keyword_inputs` 用于把本次 discovery request 的关键词上下文回写到候选记录。

## API 变更

首版建议增加一个开发期手动触发接口，模式对齐现有 `/dev/job-sources/{source_id}/crawl`：

```text
POST /dev/source-discovery/run
```

请求体：

```json
{
  "seed_urls": ["https://example.edu.cn/jobs", "https://example.com"],
  "keywords": ["数据分析 实习", "校招 产品运营"],
  "max_depth": 1,
  "max_candidates": 50
}
```

响应体建议：

```json
{
  "task_id": "rq-job-id",
  "task_run_id": "uuid",
  "status": "queued"
}
```

接口职责：

1. 做输入校验，不做实际抓取。
2. 创建 `task_run`。
3. 通过 RQ 入队 discovery worker。
4. 返回任务 ID 与状态。

首版不增加查询结果 API；候选结果可先通过已有候选来源查询能力或数据库检查验证。若仓库还没有候选列表 API，也不在本 issue 扩展。

## 异步任务变更

### 任务类型与队列

新增：

1. `task_type = "source_discovery"`
2. `queue_name = "source-discovery"`

对应新增 queue helper：

1. `enqueue_source_discovery(payload, task_run_id)`
2. `run_source_discovery(task_run_id, payload)`

设计上保持和 `enqueue_crawl_job_source()` / `run_crawl_job_source()` 一致，降低后续维护成本。

### 输入结构

建议在 `backend/app/jobs/discovery.py` 内定义：

```python
@dataclass(slots=True)
class SourceDiscoveryInput:
    seed_urls: list[str]
    keywords: list[str]
    max_depth: int = 1
    max_candidates: int = 50
```

规则：

1. `seed_urls` 可为空，但当 `seed_urls` 与 `keywords` 同时为空时拒绝请求。
2. `keywords` 可为空；首版只记录上下文，不主动请求搜索引擎。
3. `max_depth` 首版仅支持 `0` 或 `1`。
4. `max_candidates` 必须为正整数，并设置硬上限，例如 `200`，防止单任务无限扩散。

### 执行流程

`discover_source_candidates(session, task_run_id, payload)` 建议流程：

1. 读取并校验 `task_run`。
2. `mark_task_running(task_run)`。
3. 记录 `load_inputs` 事件，保存 seed 数量、keyword 数量、`max_depth`、`max_candidates`。
4. 规范化 `seed_urls`。
5. 以顺序方式遍历 seed，首版不做并发抓取，先保证行为可测。
6. 对每个 seed：
   1. 记录 `fetch_seed_page` 事件。
   2. 用 `httpx` 抓取 HTML。
   3. 用 `selectolax` 提取 `<a>` 链接、页面标题、链接文本。
   4. 过滤非 `http/https`、文件资源链接、锚点、`javascript:`、`mailto:`、空链接。
   5. 将相对链接解析为绝对链接，并通过 `w3lib` canonicalization 标准化。
   6. 判断是否同域或可信外链。
   7. 对链接文本、URL path、页面标题做关键字匹配。
   8. 若匹配则推断 `source_type_guess`，并通过 `create_or_get_discovered_source_candidate()` 入池。
   9. 记录本 seed 的 `new_candidates`、`duplicate_candidates`、`filtered_links`、`failed_links` 计数。
7. 若达到 `max_candidates`，提前停止后续 seed 遍历，并写入 `limit_reached` 事件。
8. 整体任务完成后，根据统计调用 `mark_task_succeeded()`。

### 任务结果统计

`task_run.output_summary` 建议至少包含：

```json
{
  "seed_count": 2,
  "seed_succeeded": 1,
  "seed_failed": 1,
  "candidate_count": 7,
  "new_candidates": 5,
  "duplicate_candidates": 2,
  "filtered_links": 18,
  "limit_reached": false
}
```

要求：

1. 当所有 seed 都失败时，任务状态为 `failed`。
2. 当至少一个 seed 成功完成解析时，即使 `candidate_count = 0`，任务也标记为 `succeeded`。
3. 单个 seed 失败只增加 `seed_failed`，不应直接终止整个任务。

## AI 能力变更

无 AI 能力变更。

本 issue 明确不接入 LLM，也不调用 OpenAI API。页面是否像职位来源完全基于规则：

1. URL path 关键字。
2. 链接文本关键字。
3. 页面标题关键字。
4. 域名与链接来源关系。

## 权限与状态流转

本 issue 不改变 `DiscoveredSourceCandidate` 的主状态流转规则。

新候选入池时保持：

1. `status = new`
2. `validation_status = not_started`

原因：

1. discovery 只负责“发现候选”，不负责验证通过与否。
2. `ISS-038` 将从 `new -> validating -> pending_review/rejected` 推进状态。

任务本身的 `TaskRunStatus` 流转：

```text
queued -> running -> succeeded
queued -> running -> failed
```

## 错误处理

### 错误分层

建议新增 `SourceDiscoveryError`，并按可恢复性分类：

1. `invalid_discovery_input`
2. `task_run_not_found`
3. `seed_fetch_timeout`
4. `seed_fetch_network_error`
5. `seed_parse_error`
6. `candidate_url_invalid`
7. `unexpected_error`

### 单 seed 失败策略

对于单个 seed：

1. 抓取失败时记录 `task_event(status=failed)`。
2. 将失败原因写入该事件的 `error_reason`。
3. 继续处理下一个 seed。

### 整体失败策略

以下场景整体任务失败：

1. `task_run` 不存在。
2. 输入参数非法。
3. 所有 seed 全部失败，且没有任何一个 seed 成功完成解析。
4. worker 级不可恢复异常导致无法继续。

### 跳过策略

以下链接直接跳过，不视为任务失败：

1. 非 `http/https`。
2. 以 `.pdf`、`.doc`、`.docx`、`.xls`、`.xlsx`、`.zip`、`.jpg`、`.png` 等明显资源结尾。
3. 站内锚点或空链接。
4. canonicalization 后 URL 非法。
5. 超出 `max_depth` 或超出 `max_candidates` 后的剩余链接。

## 可观测性与审计

复用 `backend/app/tasks/service.py`，事件模型参考 `crawl_job_source()`，但事件语义要换成 discovery 场景。

建议事件序列：

1. `load_inputs`
2. `fetch_seed_page`
3. `extract_links`
4. `filter_links`
5. `persist_candidate`
6. `complete_seed`
7. `limit_reached`（可选）
8. `complete_task`

示例：

```text
sequence=1  load_inputs
sequence=2  fetch_seed_page
sequence=3  extract_links
sequence=4  filter_links
sequence=5  persist_candidate
sequence=6  complete_seed
```

`input_summary` / `output_summary` 建议保留高价值摘要，而不是堆整页 HTML 或全量 URL 列表：

1. `seed_url`
2. `fetch_mode`
3. `links_extracted`
4. `links_kept`
5. `matched_keywords`
6. `candidate_created`
7. `candidate_duplicate`

不写入内容：

1. 原始 HTML
2. 超长链接列表
3. 未来可能包含敏感 query 参数的整页上下文

## 测试计划

### 单元测试

新增 `backend/tests/test_source_discovery_parsers.py`，覆盖：

1. `selectolax` 正常提取 `<a>` 链接与页面标题。
2. 相对链接转绝对链接。
3. 非法链接与资源链接过滤。
4. 关键字命中规则。
5. `source_type_guess` 推断规则。
6. trusted external 与 same-domain 规则判断。

### 服务测试

新增 `backend/tests/test_source_discovery_service.py`，覆盖：

1. 成功从 fixture HTML 提取候选并入池。
2. 重复链接不会重复创建候选。
3. 单个 seed 抓取失败时任务继续执行。
4. 所有 seed 失败时任务失败。
5. 没有候选时任务成功且 `candidate_count = 0`。
6. 达到 `max_candidates` 后提前停止。
7. `task_runs` / `task_events` 正确写入状态与摘要。

### API 测试

若本 issue 增加开发接口，则补充 `backend/tests/test_source_discovery_api.py`：

1. 合法请求可创建 `task_run` 并成功入队。
2. 空输入返回校验错误。
3. 队列不可用时返回对应错误。

### Fixture 设计

建议新增：

1. `backend/tests/fixtures/discovery/seed_company_jobs.html`
2. `backend/tests/fixtures/discovery/seed_school_board.html`
3. `backend/tests/fixtures/discovery/seed_no_candidates.html`

fixture 内容应包含：

1. 同域招聘链接
2. 非招聘链接
3. 文件资源链接
4. 外部可信招聘页链接
5. 重复链接的不同 query 形式

## 实现清单

1. 新增 discovery 输入 dataclass 与错误类型。
2. 新增 discovery queue 封装，复用 `Redis + RQ`。
3. 新增 discovery 编排函数，负责创建/推进 `task_run`。
4. 新增 HTML 解析与链接过滤函数，接入 `selectolax`。
5. 新增 URL 解析与 canonicalization 适配，复用 `ISS-036` helper。
6. 实现候选规则判定与 `source_type_guess` 推断。
7. 接入 `create_or_get_discovered_source_candidate()` 完成幂等入池。
8. 在 `router.py` 增加开发期手动触发入口。
9. 增加 parser/service/API 测试与 fixture。
10. 运行针对 discovery、discovered source、job crawling 的相关测试，确认没有回归。

## 剩余风险

1. `keywords` 在首版只做上下文记录，不做主动搜索，因此“关键词驱动发现”能力会弱于 issue 标题的直觉预期，需要在实现和验收时明确口径。
2. trusted external 规则若定义过宽，可能引入大量非招聘链接；建议首版只允许少量显式规则，例如同 registrable domain 或链接文本强命中时才保留。
3. `source_type_guess` 首版只能做保守推断，不能把它当作最终来源类型。
4. 当前 `backend/app/jobs/queue.py` 只定义了 `job-crawling` 队列。若 discovery 单独建队列，需要确认 worker 启动参数是否同步更新；若暂时沿用同一队列，则要在实现计划里说明这是 MVP 决策。
5. 现有 `crawl_job_source()` 对“无链接”直接判失败，而 discovery 需要“无候选也可成功”。实现时要避免直接照搬该错误语义。
