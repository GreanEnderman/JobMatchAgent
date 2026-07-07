# ISS-038 实现候选来源自动验证任务 Technical Design

## 已批准范围摘要

`ISS-038` 在现有候选来源发现链路基础上，新增一个独立的候选自动验证任务。该任务只消费 `DiscoveredSourceCandidate`，验证页面可访问性、招聘相关性、职位链接结构和少量职位详情样本，最终把结果回写到候选池字段与 `task_runs` / `task_events`，不创建正式 `JobSource`，不写入 `RawJob`，不接入 `LLM`、`Playwright` 或其他动态抓取兜底。

当前仓库已经具备以下可复用能力：

1. `backend/app/jobs/discovered_source_service.py`
   已有候选来源查询、状态流转、`mark_candidate_validation_result()` 和 `new -> validating -> pending_review/rejected` 的状态规则。
2. `backend/app/jobs/discovery.py`
   已有 `ISS-037` 的 discovery task 编排模式、统计结构和 `task_events` 接入模式。
3. `backend/app/jobs/discovery_queue.py`
   已有 source discovery 独立队列封装，可作为 validation queue 设计参考。
4. `backend/app/jobs/discovered_source_helpers.py`
   已有 URL canonicalization 与 domain extraction helper。
5. `backend/app/jobs/fetchers.py`
   已有 `fetch_html_with_httpx()` 静态抓取入口，可继续作为首版 fetcher。
6. `backend/app/tasks/service.py`
   已有 `create_task_run()`、`append_task_event()`、`mark_task_running()`、`mark_task_succeeded()`、`mark_task_failed()`。

本设计应沿用这些边界，避免为验证任务重复造新的任务框架或正式抓取链路。

## 影响模块

1. `backend/app/jobs/source_validation.py`
   新增候选验证任务的主编排模块，职责类似 `discovery.py`，但输入单位从 seed URL 变成 candidate。
2. `backend/app/jobs/source_validation_queue.py`
   新增 validation queue 封装，职责类似 `discovery_queue.py`。
3. `backend/app/jobs/source_validation_parsers.py`
   新增页面级验证辅助逻辑，包括 structured data 提取、正文提取、职位链接候选筛选、样本详情摘要提取、登录/验证码/非 HTML 判定。
4. `backend/app/jobs/discovery_parsers.py`
   可选择补充“列表页职位链接判定”的可复用函数；若改动过大，则保持 discovery 与 validation parser 分离。
5. `backend/app/jobs/discovered_source_service.py`
   复用现有状态变更与结果回写能力；必要时只补最小 helper，不重写现有状态机。
6. `backend/app/jobs/router.py`
   增加开发期手动触发 validation 的 endpoint。
7. `backend/tests/test_source_validation_service.py`
   新增验证任务主流程测试。
8. `backend/tests/test_source_validation_parsers.py`
   新增 parser / scoring / 降级规则测试。
9. `backend/tests/test_source_validation_api.py`
   新增 validation 手动触发接口测试。
10. `backend/tests/fixtures/source_validation/`
   新增候选列表页、候选详情页、登录页、验证码页、非招聘页、结构化数据成功/失败等 fixtures。

## 数据模型变更

本 issue 不新增数据库表，也不修改 `DiscoveredSourceCandidate` 主结构。复用 `ISS-036` 已有字段：

1. `status`
   作为候选主状态，按 `new/rejected -> validating -> pending_review/rejected` 推进。
2. `validation_status`
   用于表达 `not_started/running/passed/failed`。
3. `confidence_score`
   保存 0..100 的验证分值。
4. `sample_job_count`
   保存本次验证确认到的职位样本数量。
5. `rejection_reason`
   保存最终拒绝原因或关键失败原因。
6. `last_checked_at`
   保存最近一次验证时间。
7. `candidate_metadata`
   继续作为扩展字段，用于存储验证证据摘要，而不是全文内容。

建议本 issue 统一扩展 `candidate_metadata.validation` 结构，避免把验证证据散落到顶层字段：

```json
{
  "validation": {
    "checked_url": "https://example.com/careers",
    "fetch_mode": "http",
    "content_type": "text/html",
    "page_title": "校园招聘 - 示例公司",
    "page_kind": "listing",
    "structured_data_detected": true,
    "structured_data_types": ["JobPosting", "CollectionPage"],
    "content_signals": ["招聘", "职位", "校招"],
    "job_link_samples": [
      "https://example.com/careers/123",
      "https://example.com/careers/456"
    ],
    "sample_jobs": [
      {
        "url": "https://example.com/careers/123",
        "title": "数据分析实习生",
        "has_description": true
      }
    ],
    "degraded_steps": ["trafilatura_failed"],
    "score_breakdown": {
      "reachable": 20,
      "relevance": 18,
      "link_structure": 20,
      "sample_details": 25,
      "source_trust": 12
    }
  }
}
```

规则：

1. `candidate_metadata` 只保留摘要，不保存整页 HTML、完整正文、完整 JSON-LD 原文，避免膨胀和审计噪音。
2. 若候选已有 discovery metadata，新验证数据写入 `candidate_metadata.validation`，不能覆盖已有 discovery 证据。
3. `degraded_steps` 用于记录 `trafilatura` / `extruct` 降级，不等价于任务失败。

## API 变更

建议增加一个开发期手动触发接口，对齐现有 discovery / crawl 的模式：

```text
POST /dev/source-validation/run
```

请求体建议：

```json
{
  "candidate_ids": [
    "11111111-1111-1111-1111-111111111111",
    "22222222-2222-2222-2222-222222222222"
  ],
  "limit": 20
}
```

说明：

1. `candidate_ids` 可选。
   为空时表示批量拉取一批待验证候选，首版建议只选择 `status in {new, rejected}` 的记录，并按 `created_at asc` 或 `last_checked_at asc nulls first` 处理。
2. `limit` 可选。
   用于限制本次批量验证数量，避免开发接口误触全量。

响应体建议：

```json
{
  "task_id": "rq-validation-1",
  "task_run_id": "uuid",
  "status": "queued"
}
```

接口职责：

1. 校验输入，不实际执行验证。
2. 创建 `task_run`。
3. 通过 RQ 入队 validation worker。
4. 返回任务 ID 和状态。

本 issue 不新增候选详情查询 API，也不新增运营页面 API；`ISS-039` 再消费验证结果。

## 前端变更

无前端实现变更。

原因：

1. `ISS-038` 聚焦后端验证任务与审计闭环。
2. `frontend-design.md` 中的候选审核页依赖 `confidence_score`、`sample_job_count`、`validation_status`、`rejection_reason` 等字段，本 issue 只需保证这些字段可被后续页面消费。
3. 如果需要开发期验证，可暂时依赖 `/dev/source-validation/run` 和数据库 / 现有查询接口检查结果。

## 异步任务变更

### 任务类型与队列

新增：

1. `task_type = "source_validation"`
2. `queue_name = "source-validation"`

对应 queue helper：

1. `enqueue_source_validation(task_run_id, payload)`
2. `run_source_validation(task_run_id, payload)`

整体设计与 `discovery_queue.py` 保持一致，降低维护成本。

### 输入结构

建议在 `backend/app/jobs/source_validation.py` 定义：

```python
@dataclass(slots=True)
class SourceValidationInput:
    candidate_ids: list[UUID]
    limit: int = 20
```

规则：

1. `candidate_ids` 可为空，表示按规则自动挑选待验证候选。
2. `limit` 必须为正整数，并设置上限，例如 `100`。
3. 若 `candidate_ids` 非空，则 `limit` 只作为安全上限，不参与二次筛选。

### 执行流程

`validate_source_candidates(session, task_run_id, payload)` 建议流程：

1. 读取并校验 `task_run`。
2. `mark_task_running(task_run)`。
3. 解析输入并写入 `load_inputs` 事件。
4. 加载待验证候选列表：
   1. 若传入 `candidate_ids`，按 ID 查询。
   2. 若未传入，则查询 `status in {new, rejected}` 且尚未转换的候选。
5. 对每个 candidate 顺序执行验证，首版不做并发，优先保证行为可测和事件顺序稳定。
6. 单个 candidate 的处理流程：
   1. 调用 `update_discovered_source_candidate_status(..., status=VALIDATING)`。
   2. 写入 `start_candidate_validation` 事件。
   3. 使用 `fetch_html_with_httpx()` 获取 HTML。
   4. 判定是否为 HTML、是否疑似登录/验证码页、是否为空页面。
   5. 调用 `extruct` 尝试提取 structured data。
   6. 调用 `trafilatura` 尝试提取正文。
   7. 调用 `selectolax` 解析页面标题、链接、基础 DOM 信号。
   8. 判断页面类型：
      1. `listing`：能提取多个职位链接。
      2. `detail`：当前页本身像单条职位详情。
      3. `unknown`：无法稳定归类。
   9. 若是 `listing`，抽取最多 3 条职位链接样本并抓取详情页摘要。
   10. 若是 `detail`，直接把当前页作为 1 条样本职位。
   11. 计算 `score_breakdown` 和 `confidence_score`。
   12. 基于规则得到 `passed`、`sample_job_count`、`rejection_reason`。
   13. 调用 `mark_candidate_validation_result()` 回写结果。
   14. 更新 `candidate_metadata.validation`。
   15. 写入 `complete_candidate_validation` 事件。
7. 所有 candidate 处理结束后，写入 `complete_task` 事件并 `mark_task_succeeded()`。
8. 若输入非法、`task_run` 丢失或整个 worker 发生不可恢复错误，则 `mark_task_failed()`。

### 候选选择策略

首版建议保守：

1. 默认只处理 `status = new` 或 `status = rejected` 的候选。
2. 不处理 `pending_review`、`approved`、`converted`，避免覆盖运营已决策结果。
3. 允许 `rejected -> validating`，以支持人工或定时重新验证。

### 单 candidate 的结果规则

沿用 issue 中建议并细化为：

1. `confidence_score >= 70` 且 `sample_job_count > 0`
   `passed = true`，目标状态 `pending_review`。
2. `confidence_score >= 50` 且 `sample_job_count == 0`
   `passed = true`，目标状态 `pending_review`，但在 `candidate_metadata.validation` 中保留 `low_sample_confidence = true`。
3. `confidence_score < 50`
   `passed = false`，目标状态 `rejected`。
4. 出现 `network_error`、`non_html`、`login_page`、`captcha_page`
   `passed = false`，目标状态 `rejected`，并写入明确 `rejection_reason`。

## AI 能力变更

无 AI 能力变更。

本 issue 明确不引入 `LLM` 或 OpenAI API，页面判断完全基于规则与开源解析工具：

1. `extruct`
   用于 structured data 优先判定。
2. `trafilatura`
   用于提取主正文，降低导航/页脚噪声。
3. `selectolax`
   用于 DOM 解析、标题、链接与基础节点特征提取。

## 权限与状态流转

`DiscoveredSourceCandidate` 状态流转沿用现有 service 规则：

```text
new -> validating -> pending_review
new -> validating -> rejected
rejected -> validating -> pending_review
rejected -> validating -> rejected
```

任务本身的 `TaskRunStatus`：

```text
queued -> running -> succeeded
queued -> running -> failed
```

重要约束：

1. validation 只允许推动候选验证状态，不允许创建或绑定正式 `JobSource`。
2. validation 不消费 `crawl_job_source()` 的 `RawJob` 写入逻辑。
3. `pending_review` 之后的人工批准、拒绝、转正式来源仍属于 `ISS-039`。

## 错误处理

### 错误分类

建议新增 `SourceValidationError`，错误码至少包括：

1. `invalid_validation_input`
2. `task_run_not_found`
3. `candidate_not_found`
4. `candidate_status_transition_not_allowed`
5. `candidate_fetch_timeout`
6. `candidate_fetch_network_error`
7. `candidate_non_html`
8. `candidate_empty_page`
9. `candidate_login_page`
10. `candidate_captcha_page`
11. `candidate_parse_error`
12. `queue_unavailable`
13. `unexpected_error`

### 工具降级规则

1. `extruct` 失败：
   记录 `structured_data_extract_failed` 到 `degraded_steps` 和 `task_events`，继续执行 DOM / 正文规则。
2. `trafilatura` 失败：
   记录 `trafilatura_failed` 到 `degraded_steps` 和 `task_events`，继续执行 DOM / structured data 规则。
3. `selectolax` 失败：
   这是主路径失败，candidate 记为失败并进入 `rejected`。

### 单 candidate 失败策略

对于单个 candidate：

1. 网络失败、非 HTML、登录页、验证码页、解析错误都只影响当前 candidate。
2. 当前 candidate 失败时：
   1. 记录失败事件。
   2. 回写 `rejection_reason`。
   3. 继续处理下一个 candidate。

### 整体任务失败策略

以下场景整体任务失败：

1. `task_run` 不存在。
2. 输入参数非法。
3. worker 级不可恢复异常导致无法继续处理。

说明：

1. 即使所有 candidate 都被判为 `rejected`，任务本身仍应是 `succeeded`，因为这是业务结果，不是任务执行异常。
2. “失败 candidate 数量很多”不等于任务失败。

## 可观测性与审计

复用 `backend/app/tasks/service.py` 的 task 运行日志能力。建议事件序列：

1. `load_inputs`
2. `load_candidates`
3. `start_candidate_validation`
4. `fetch_candidate_page`
5. `extract_structured_data`
6. `extract_main_content`
7. `extract_job_links`
8. `fetch_sample_job_detail`
9. `score_candidate`
10. `complete_candidate_validation`
11. `complete_task`

事件摘要建议保留：

1. `candidate_id`
2. `candidate_url`
3. `page_title`
4. `page_kind`
5. `content_type`
6. `structured_data_detected`
7. `sample_job_count`
8. `confidence_score`
9. `rejection_reason`
10. `degraded_steps`

不写入内容：

1. 原始 HTML
2. 大段正文全文
3. 完整 JSON-LD 原文
4. 过长链接全集

`task_run.output_summary` 建议至少包含：

```json
{
  "candidate_count": 20,
  "validated_count": 20,
  "pending_review_count": 8,
  "rejected_count": 12,
  "network_error_count": 3,
  "non_html_count": 1,
  "login_or_captcha_count": 2,
  "degraded_count": 5
}
```

## 测试计划

### 单元测试

新增 `backend/tests/test_source_validation_parsers.py`，覆盖：

1. `extruct` 成功提取 `JobPosting` / 列表页结构化数据。
2. `extruct` 失败时返回降级结果而不是抛出致命错误。
3. `trafilatura` 成功提取正文关键词。
4. `trafilatura` 失败时返回降级结果。
5. 列表页职位链接提取与样本上限控制。
6. 详情页识别。
7. 登录页 / 验证码页 / 非 HTML 页面识别。
8. `confidence_score` 各维度打分与阈值判定。

### 服务测试

新增 `backend/tests/test_source_validation_service.py`，覆盖：

1. 高分候选进入 `pending_review`。
2. 低分候选进入 `rejected`。
3. 网络失败候选进入 `rejected`，但任务继续。
4. 无职位链接但高相关页面进入 `pending_review` 且标记低样本。
5. 重复验证 `rejected -> validating -> pending_review/rejected` 路径。
6. `candidate_metadata.validation` 正确合并，而不覆盖 discovery metadata。
7. `task_runs` / `task_events` 写入正确。
8. 所有 candidate 都被业务性拒绝时，任务整体仍 `succeeded`。

### API 测试

新增 `backend/tests/test_source_validation_api.py`，覆盖：

1. 合法请求可创建 `task_run` 并成功入队。
2. 空输入时默认走批量候选模式。
3. 非法 `limit` 或非法 `candidate_ids` 返回校验错误。
4. 队列不可用时返回 `503 queue_unavailable`。

### Fixture 设计

建议新增：

1. `backend/tests/fixtures/source_validation/listing_with_job_links.html`
2. `backend/tests/fixtures/source_validation/detail_job_posting.html`
3. `backend/tests/fixtures/source_validation/login_page.html`
4. `backend/tests/fixtures/source_validation/captcha_page.html`
5. `backend/tests/fixtures/source_validation/non_job_content.html`
6. `backend/tests/fixtures/source_validation/structured_data_jobposting.html`

fixture 内容需覆盖：

1. 标题关键词命中
2. 正文关键词命中
3. 列表页多职位链接
4. 单职位详情
5. JSON-LD `JobPosting`
6. 登录/验证码/无关页面噪音

## 实现清单

1. 新增 `SourceValidationInput`、`SourceValidationStats`、`SourceValidationError`。
2. 新增 `source_validation_queue.py`，接入独立 `source-validation` 队列。
3. 新增 validation 编排函数，复用 `task_runs` / `task_events`。
4. 新增 candidate 加载逻辑，支持按 ID 与自动筛选两种模式。
5. 新增 parser/helper，接入 `selectolax`、`trafilatura`、`extruct`。
6. 实现列表页/详情页识别、样本职位抽取和详情摘要抓取。
7. 实现 `confidence_score` 与 `score_breakdown` 规则。
8. 接入 `update_discovered_source_candidate_status()` 与 `mark_candidate_validation_result()`。
9. 设计并实现 `candidate_metadata.validation` 合并策略。
10. 在 `router.py` 增加 `/dev/source-validation/run`。
11. 增加 parser/service/API 测试与 fixtures。
12. 运行与 discovery / discovered source service 相关测试，确认无回归。

## 剩余风险

1. `mark_candidate_validation_result()` 当前只接收 `passed` 布尔值，低样本但高分的 `pending_review` 语义可以承载，但“低置信说明”需要额外落在 `candidate_metadata.validation`，不能只依赖状态字段。
2. `fetch_html_with_httpx()` 当前只返回文本，不直接暴露 `Content-Type` 和最终响应信息。若非 HTML 判定需要更稳，可能需要在验证路径新增一个返回 `response` 元数据的 fetch helper。
3. discovery parser 当前关键词集合有编码异常和发现导向倾向，validation 不应直接复用所有 discovery 规则，否则可能把“像招聘链接”误当成“验证通过”。
4. 若候选页面高度依赖前端渲染，首版静态抓取会误拒绝一部分真实来源；这是已知范围边界，应留给 `ISS-042`。
5. 登录页、验证码页识别规则若过于宽松，会造成误通过；若过严，会误拒绝普通企业官网，需在测试夹具中收紧样本覆盖。
