# ISS-038 实现候选来源自动验证任务 Implementation Plan

## 实现目标

在现有 `DiscoveredSourceCandidate` 候选池、`Redis + RQ`、`task_runs` / `task_events`、`ISS-037` discovery task 和候选状态服务基础上，新增一个最小可用的候选来源自动验证任务。该任务负责：

1. 选择待验证候选。
2. 对候选页面执行静态抓取。
3. 用 `extruct`、`trafilatura`、`selectolax` 提取结构化数据、正文和链接信号。
4. 判断候选是否像职位来源或职位详情页。
5. 抽取最多 1 到 3 条样本职位。
6. 计算 `confidence_score`。
7. 回写 `validation_status`、`sample_job_count`、`last_checked_at`、`rejection_reason`。
8. 将候选状态推进到 `pending_review` 或 `rejected`。
9. 把关键过程与降级信息写入 `task_events`。

本实现保持在后端异步任务与开发接口范围内，不实现运营页面，不创建正式 `JobSource`，不写入 `RawJob`，不接入 `LLM` 或动态渲染兜底。

## 可能变更的文件与模块

1. `backend/app/jobs/source_validation.py`
   新增 validation 主编排、输入结构、统计结构、错误分类。
2. `backend/app/jobs/source_validation_queue.py`
   新增 validation 的 RQ 队列封装和 worker 入口。
3. `backend/app/jobs/source_validation_parsers.py`
   新增页面判定、structured data 提取、正文提取、职位链接提取、样本职位摘要提取与评分辅助。
4. `backend/app/jobs/discovered_source_service.py`
   如有必要，补充最小 helper 以支持 validation metadata 合并或批量候选加载，但不重写现有状态机。
5. `backend/app/jobs/fetchers.py`
   若非 HTML 判定需要响应元数据，补充一个 validation 专用 fetch helper；否则保持不动。
6. `backend/app/jobs/router.py`
   增加 `POST /dev/source-validation/run` 请求/响应模型与接口。
7. `backend/tests/test_source_validation_parsers.py`
   新增 parser 与评分规则测试。
8. `backend/tests/test_source_validation_service.py`
   新增 validation 服务测试。
9. `backend/tests/test_source_validation_api.py`
   新增 validation API 测试。
10. `backend/tests/fixtures/source_validation/*.html`
   新增列表页、详情页、登录页、验证码页、非招聘页等 fixtures。
11. `backend/pyproject.toml`
   若当前依赖中尚未声明 `trafilatura` 或 `extruct`，在此补充依赖声明。

## 构建顺序

### 1. 先锁定 parser / scoring 纯逻辑

先实现不依赖数据库、不依赖队列的页面判定与评分逻辑，避免 service 层在联调时频繁被迫改结构。

建议顺序：

1. 在 `backend/app/jobs/source_validation_parsers.py` 定义基础 dataclass：
   1. `ValidationFetchResult`
   2. `StructuredDataSummary`
   3. `PageSignals`
   4. `SampleJobSummary`
   5. `CandidateValidationDecision`
2. 封装纯函数：
   1. `detect_page_accessibility(...)`
   2. `extract_structured_data_summary(...)`
   3. `extract_main_content_summary(...)`
   4. `extract_job_link_samples(...)`
   5. `extract_job_detail_summary(...)`
   6. `detect_page_kind(...)`
   7. `score_candidate_validation(...)`
3. 先用 fixture 把以下规则锁住：
   1. 非 HTML 拒绝
   2. 登录页 / 验证码页拒绝
   3. 列表页样本提取
   4. 单详情页识别
   5. `trafilatura` / `extruct` 失败降级
   6. 评分阈值

原因：

1. 评分逻辑最容易反复调整。
2. 先把“页面像不像职位来源”的判断收敛，后面的异步任务编排会更稳定。

### 2. 再实现 validation service 编排

在 `backend/app/jobs/source_validation.py` 新增：

1. `SourceValidationError`
2. `SourceValidationInput`
3. `EnqueuedSourceValidationTask`
4. `SourceValidationStats`
5. `enqueue_source_validation_run(session, payload, trigger_source=...)`
6. `validate_source_candidates(session, task_run_id, payload)`

关键要求：

1. 任务模式对齐 `discovery.py`：
   1. 先创建 `task_run`
   2. 再调用 queue helper
   3. worker 中读取 `task_run`
   4. 顺序写 `task_events`
   5. 任务结束后统一写 `output_summary`
2. candidate 结果回写必须统一通过 `discovered_source_service.py`：
   1. `update_discovered_source_candidate_status(..., status=VALIDATING)`
   2. `mark_candidate_validation_result(...)`
3. 任务要把业务性拒绝和执行性失败区分清楚：
   1. candidate 被拒绝不等于任务失败
   2. 只有输入非法、`task_run` 丢失、worker 级不可恢复错误才让任务失败

### 3. 再接入 queue 层

在 `backend/app/jobs/source_validation_queue.py` 新增：

1. `SOURCE_VALIDATION_QUEUE_NAME = "source-validation"`
2. `get_source_validation_queue()`
3. `enqueue_source_validation(task_run_id, payload)`
4. `run_source_validation(task_run_id: str, payload: dict[str, object])`

实现要求：

1. 模式对齐 `discovery_queue.py`。
2. 使用独立队列名，但继续复用现有 Redis 连接。
3. worker 代码只负责：
   1. 建 session
   2. 调 `validate_source_candidates()`
   3. `commit/rollback`

### 4. 再补开发接口

在 `backend/app/jobs/router.py` 新增：

1. `SourceValidationRunRequest`
2. `SourceValidationRunResponse`
3. `POST /dev/source-validation/run`

接口行为：

1. 校验 `candidate_ids` 与 `limit`
2. 调用 `enqueue_source_validation_run()`
3. 成功时 `session.commit()`
4. 失败时 `session.rollback()`
5. 错误映射沿用 `_status_for_error()`

## 详细实现步骤

### 1. 补依赖与导入边界

1. 检查 `backend/pyproject.toml` 是否已声明：
   1. `selectolax`
   2. `trafilatura`
   3. `extruct`
2. 若缺失，仅补本 issue 必需依赖，不引入 `Playwright`、`Crawl4AI`、`Firecrawl`、`LLM` SDK。
3. parser 文件内对第三方库导入保持局部化或边界清晰，避免导入失败影响无关模块测试。

### 2. 实现 parser 与评分规则

1. 新建 `backend/app/jobs/source_validation_parsers.py`
2. 页面判定按三层组织：
   1. 抓取层结果判定
   2. 页面信号提取
   3. 评分与业务决策
3. 评分维度首版固定为：
   1. 可访问性 `0..20`
   2. 页面相关性 `0..20`
   3. 链接结构 `0..20`
   4. 样本详情 `0..25`
   5. 来源可信度 `0..15`
4. 页面相关性建议综合：
   1. `title`
   2. `trafilatura` 正文关键词
   3. structured data 类型
   4. DOM 内招聘关键词
5. 页面类型建议：
   1. `listing`
   2. `detail`
   3. `unknown`
6. 登录/验证码识别先做保守规则：
   1. 标题关键词
   2. 正文关键词
   3. 表单 / 验证码常见 DOM 特征

### 3. 实现 validation 输入、候选加载与循环编排

1. 在 `source_validation.py` 定义输入 dataclass：
   1. `candidate_ids: list[UUID]`
   2. `limit: int = 20`
2. 定义输入校验：
   1. `limit` 为正整数且有上限
   2. `candidate_ids` 去重
3. 定义候选加载逻辑：
   1. 显式 `candidate_ids` 模式
   2. 自动选择模式
4. 自动选择模式建议：
   1. 只取 `status in {NEW, REJECTED}`
   2. 排除 `CONVERTED`
   3. 按 `last_checked_at asc nulls first, created_at asc` 或保守顺序处理
5. 先把待处理 candidate 列表写入 `load_candidates` 事件摘要，不写整页内容。

### 4. 实现单 candidate 验证流程

1. 封装 `_validate_candidate(...)`
2. 对每个 candidate 的顺序固定为：
   1. 标记 `VALIDATING`
   2. 抓取页面
   3. 判定可访问性与内容类型
   4. structured data 提取
   5. 正文提取
   6. DOM/链接提取
   7. 页面类型判定
   8. 样本职位抽取
   9. 样本详情提取
   10. 评分
   11. 回写结果
3. metadata 合并规则：
   1. 保留原有 discovery metadata
   2. 新增或更新 `candidate_metadata["validation"]`
   3. 不覆盖无关字段
4. 首版样本上限：
   1. 列表页最多抓取 3 条详情样本
   2. 单详情页最多记 1 条样本

### 5. 实现结果回写与状态推进

1. 先调用 `update_discovered_source_candidate_status(..., VALIDATING)`
2. 再调用 `mark_candidate_validation_result(...)`
3. `passed` 判定规则：
   1. `score >= 70 and sample_job_count > 0` -> `True`
   2. `score >= 50 and sample_job_count == 0` -> `True`
   3. 其他 -> `False`
4. `rejection_reason` 规则：
   1. 网络失败 -> 固定错误码
   2. 非 HTML -> 固定错误码
   3. 登录页 / 验证码页 -> 固定错误码
   4. 分数不足 -> 统一低分原因
5. “低样本但通过”需要额外写 metadata 标识，不能只靠状态表达。

### 6. 实现任务审计与摘要

1. 每个 task 至少写：
   1. `load_inputs`
   2. `load_candidates`
   3. `complete_task`
2. 每个 candidate 至少写：
   1. `start_candidate_validation`
   2. `fetch_candidate_page`
   3. `score_candidate`
   4. `complete_candidate_validation`
3. `extruct` / `trafilatura` 降级时写单独事件或在相关事件摘要中带：
   1. `degraded_steps`
4. `task_run.output_summary` 统一聚合：
   1. `candidate_count`
   2. `validated_count`
   3. `pending_review_count`
   4. `rejected_count`
   5. `network_error_count`
   6. `non_html_count`
   7. `login_or_captcha_count`
   8. `degraded_count`

### 7. 接入路由层

1. 在 `router.py` 增加 validation 请求/响应模型
2. 接口只做参数装配和错误映射，不内联业务逻辑
3. 若需要复用 `_status_for_error()`，优先沿用已有错误后缀语义，避免新写一套状态码判断

## 数据迁移顺序

本 issue 默认不做数据库 migration。

原因：

1. `DiscoveredSourceCandidate` 所需字段已由 `ISS-036` 提供。
2. 验证证据摘要可先落在 `candidate_metadata.validation`。
3. 如确实缺少字段，优先回退设计，避免为 MVP 扩表。

只有在以下情况同时满足时才考虑新增 migration：

1. `candidate_metadata` 无法承载首版验证摘要。
2. 后续 `ISS-039` 无法稳定读取关键验证结果。
3. 不能通过现有字段或 summary 结构解决。

## API 实现顺序

1. 先完成 parser / scoring 逻辑。
2. 再完成 service 与 queue。
3. 最后接入 `router.py`。

原因：

1. API 只是薄层。
2. 先把 service 测通，API 层测试会更简单、更稳定。

## 测试实现顺序

### 1. parser 测试先行

新增：

1. `backend/tests/test_source_validation_parsers.py`
2. `backend/tests/fixtures/source_validation/*.html`

优先锁定：

1. `extruct` 成功/失败
2. `trafilatura` 成功/失败
3. 列表页职位链接样本提取
4. 详情页识别
5. 登录页 / 验证码页 / 非招聘页拒绝
6. 评分阈值

### 2. service 测试第二层

新增 `backend/tests/test_source_validation_service.py`，建议沿用 `test_source_discovery_service.py` 和 `test_job_crawling_service.py` 的 fake session 风格。

重点覆盖：

1. 高分候选 -> `pending_review`
2. 低分候选 -> `rejected`
3. 网络失败单 candidate 不阻塞任务
4. 无职位样本但高相关页面 -> `pending_review`
5. `rejected -> validating -> pending_review/rejected` 重复验证路径
6. metadata 合并正确
7. `task_run` / `task_event` 状态正确
8. 所有候选都被拒绝时任务仍 `succeeded`

### 3. API 测试第三层

新增 `backend/tests/test_source_validation_api.py`。

重点覆盖：

1. 正常入队返回 `200`
2. 非法输入返回 `400`
3. 队列不可用返回 `503`

### 4. 回归测试第四层

至少回归：

1. `backend/tests/test_discovered_source_service.py`
2. `backend/tests/test_source_discovery_service.py`
3. `backend/tests/test_source_discovery_api.py`
4. `backend/tests/test_job_fetchers.py`

原因：

1. `ISS-038` 会共用 discovered source service
2. 可能会触碰 fetcher 或 parser 公共边界

## 手工验证路径

实现完成后按以下顺序验证：

1. 运行 parser 测试：
   1. `pytest backend/tests/test_source_validation_parsers.py`
2. 运行 validation service 测试：
   1. `pytest backend/tests/test_source_validation_service.py`
3. 运行 validation API 测试：
   1. `pytest backend/tests/test_source_validation_api.py`
4. 回归相关测试：
   1. `pytest backend/tests/test_discovered_source_service.py backend/tests/test_source_discovery_service.py backend/tests/test_source_discovery_api.py backend/tests/test_job_fetchers.py`
5. 如依赖清单有变更，再补跑：
   1. `pytest backend/tests/test_migrations.py`
6. 若本地 worker 可用，再做一次开发接口联调：
   1. 调用 `POST /dev/source-validation/run`
   2. 检查 `task_runs`
   3. 检查 `task_events`
   4. 检查 `discovered_source_candidates` 的验证字段与 metadata

## 风险与执行注意点

1. 不要把 validation 写成复用 `crawl_job_source()` 的变体。两者共享的是 fetch / parser / task 编排风格，不是数据输出目标。
2. 不要让 `trafilatura` 或 `extruct` 的失败直接导致整次 candidate 验证失败；它们是增强工具，不是主路径硬依赖。
3. 不要覆盖 discovery 阶段写入的 `candidate_metadata`；validation 必须做增量合并。
4. 不要让 `pending_review`、`approved`、`converted` 候选被自动批量重新验证，避免覆盖运营后续决策。
5. 不要为了更精确而提前引入 `Playwright`、浏览器渲染、`LLM`、外部搜索 API，这会直接越出 `ISS-038` 范围。
6. 如果 `fetchers.py` 需要返回响应头或内容类型，优先新增一个 validation 专用 helper，而不是破坏现有调用方对 `fetch_html_with_httpx()` 的简单字符串返回假设。

## 进入代码阶段后的推荐执行顺序

1. 先补依赖声明与 fixtures。
2. 再实现 `source_validation_parsers.py` 与 parser 测试。
3. 再实现 `source_validation.py` 与 `source_validation_queue.py`。
4. 必要时小幅扩展 `discovered_source_service.py` 的 metadata 合并辅助。
5. 再接入 `router.py`。
6. 最后跑测试、修回归、整理 handoff。
