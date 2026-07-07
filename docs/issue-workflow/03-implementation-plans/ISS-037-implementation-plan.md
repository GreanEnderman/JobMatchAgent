# ISS-037 实现候选来源发现任务 Implementation Plan

## 实现目标

在现有 `Redis + RQ`、`task_runs` / `task_events`、`DiscoveredSourceCandidate` 候选池能力基础上，新增一个最小可用的候选来源发现任务。该任务支持从 `seed_urls` 抓取页面、提取候选招聘链接、完成归一化与幂等入池，并保留 `keywords` 作为发现上下文。实现保持在后端异步任务与开发接口范围内，不扩展正式来源转换、前端页面和真实搜索引擎接入。

## 可能变更的文件与模块

1. `backend/app/jobs/discovery.py`
   新增 discovery 编排、执行、统计、错误处理。
2. `backend/app/jobs/discovery_queue.py`
   新增 RQ 队列接入与 worker 执行入口。
3. `backend/app/jobs/discovery_parsers.py`
   新增 HTML 解析、链接过滤、关键字匹配、来源类型推断。
4. `backend/app/jobs/router.py`
   增加 `POST /dev/source-discovery/run` 请求/响应模型与接口。
5. `backend/app/models/enums.py`
   仅在实现中确认是否需要额外字符串常量；原则上不新增 enum。
6. `backend/tests/test_source_discovery_parsers.py`
   新增 parser 级测试。
7. `backend/tests/test_source_discovery_service.py`
   新增 discovery 任务服务测试。
8. `backend/tests/test_source_discovery_api.py`
   新增开发接口测试。
9. `backend/tests/fixtures/discovery/*.html`
   新增 discovery fixture。
10. `backend/pyproject.toml` 或依赖清单文件
   若仓库尚未声明 `selectolax`，补充依赖声明；`w3lib`、`tldextract` 应只在缺失时补充。

## 构建顺序

### 1. 先补 parser 与纯函数能力

先实现不依赖数据库和队列的最小纯逻辑，降低联调复杂度。

建议顺序：

1. 在 `backend/app/jobs/discovery_parsers.py` 新增页面解析入口：
   1. `extract_candidate_links(html, page_url) -> list[...]`
   2. `filter_candidate_links(...)`
   3. `match_candidate_keywords(...)`
   4. `guess_source_type(...)`
2. 先只依赖：
   1. `selectolax` 做 `<a>` 提取与 `<title>` 读取
   2. `urllib.parse.urljoin` 做相对链接转绝对链接
   3. `ISS-036` 的 URL helper 做 canonicalization 与 domain extraction
3. 先把资源链接、非法链接、空链接、锚点过滤规则固化。
4. 用 parser 单测把关键行为锁住，再进入 service 编排。

原因：

1. parser 逻辑最容易反复调整。
2. 先锁规则，后写任务编排，能避免边写 service 边改规则导致测试不稳定。

### 2. 再实现 discovery service 编排

在 `backend/app/jobs/discovery.py` 新增：

1. `SourceDiscoveryError`
2. `SourceDiscoveryInput`
3. `EnqueuedSourceDiscoveryTask`
4. `enqueue_source_discovery_run(session, payload, trigger_source=...)`
5. `discover_source_candidates(session, task_run_id, payload)`

关键要求：

1. `enqueue_source_discovery_run()` 模式对齐 `enqueue_job_source_crawl()`：
   1. 先创建 `task_run`
   2. 再调用 queue helper
   3. 成功后把 RQ job id 写回 `task_run.task_id`
2. `discover_source_candidates()` 模式对齐 `crawl_job_source()`：
   1. 读取 `task_run`
   2. `mark_task_running`
   3. 顺序写 `task_events`
   4. 汇总统计后 `mark_task_succeeded` 或 `mark_task_failed`
3. 候选入池统一复用 `create_or_get_discovered_source_candidate()`，不要绕过 service 直接写模型。
4. `keywords` 只写入 `discovery_query` 与 `candidate_metadata.keyword_inputs`，不触发外部搜索。

### 3. 再接入 queue 层

在 `backend/app/jobs/discovery_queue.py` 新增：

1. `SOURCE_DISCOVERY_QUEUE_NAME`
2. `get_source_discovery_queue()`
3. `enqueue_source_discovery(...)`
4. `run_source_discovery(task_run_id: str, payload: dict[str, object])`

实现决策优先级：

1. 优先单独使用 `source-discovery` 队列名，和 `job-crawling` 解耦。
2. 如果当前本地 worker 启动方式还没准备好多队列，则允许首版临时复用统一 Redis 连接与同一 worker 进程，但代码层仍保留独立队列名。
3. 若运行环境要求显式启动新队列 worker，在最终实现说明与验证中写清楚。

### 4. 再接入开发接口

在 `backend/app/jobs/router.py` 新增：

1. `SourceDiscoveryRunRequest`
2. `SourceDiscoveryRunResponse`
3. `POST /dev/source-discovery/run`

接口行为：

1. 校验 `seed_urls` 与 `keywords` 至少一个非空。
2. 调用 `enqueue_source_discovery_run()`
3. 成功时 `session.commit()`
4. 失败时 `session.rollback()`
5. 错误映射复用 `_status_for_error()`

建议错误映射：

1. `*_not_found` -> `404`
2. `queue_unavailable` -> `503`
3. `invalid_discovery_input` -> `400`

## 详细实现步骤

### 1. parser 与规则实现

1. 新建 `backend/app/jobs/discovery_parsers.py`。
2. 定义关键字集合，覆盖 issue 中给出的首版词：
   1. `jobs`
   2. `careers`
   3. `join-us`
   4. `campus`
   5. `recruit`
   6. `intern`
   7. `校招`
   8. `招聘`
   9. `实习`
   10. `就业`
3. 以 URL path、anchor text、page title 三路匹配规则输出：
   1. 是否命中
   2. 命中的关键词列表
4. 增加来源类型推断：
   1. 学校/学院域名或标题强命中 -> `SCHOOL_JOB_BOARD` / `COLLEGE_JOB_BOARD`
   2. 企业 `careers` / `jobs` 页面 -> `COMPANY_CAREERS` 或 `ENTERPRISE_PUBLIC_PAGE`
   3. 通用公开招聘页 -> `JOB_SITE_PUBLIC_PAGE`
5. 保持推断保守；不确定时返回 `None` 或更宽泛的 public page 类型。

### 2. discovery 输入与统计结构实现

1. 在 `backend/app/jobs/discovery.py` 新增输入 dataclass。
2. 增加输入校验函数：
   1. 校验 `seed_urls` / `keywords`
   2. 归一化 seed URL
   3. 限制 `max_depth in {0,1}`
   4. 限制 `1 <= max_candidates <= 200`
3. 增加内部统计结构，建议 dataclass 化：
   1. `seed_count`
   2. `seed_succeeded`
   3. `seed_failed`
   4. `candidate_count`
   5. `new_candidates`
   6. `duplicate_candidates`
   7. `filtered_links`
   8. `failed_links`
   9. `limit_reached`

### 3. 每个 seed 的执行逻辑实现

1. 以 seed 为处理单元封装内部函数，例如 `_process_seed(...)`。
2. 每个 seed 的顺序：
   1. 抓取 HTML
   2. 解析标题与链接
   3. 过滤无效链接
   4. 识别候选链接
   5. 入池
   6. 返回 seed 级统计
3. 单个 seed 异常：
   1. 捕获网络异常 -> `seed_fetch_network_error` / `seed_fetch_timeout`
   2. 捕获解析异常 -> `seed_parse_error`
   3. 写 `task_event(status=failed)` 后继续下一个 seed

### 4. 候选入池与 metadata 统一

1. 构造 `DiscoveredSourceCandidateInput` 时，统一写入：
   1. `url`
   2. `title`
   3. `discovery_method`
   4. `discovery_query`
   5. `source_type_guess`
   6. `candidate_metadata`
2. `discovery_method` 规则：
   1. 来自请求 seed 自身时可用 `manual_seed`
   2. 来自 seed 页面扩散时用 `seed_expansion`
3. `discovery_query` 规则：
   1. 若存在 `keywords`，拼成稳定字符串或数组摘要
   2. 若只有 seed，可写当前 seed URL
4. 通过 service 返回值判断是否新建：
   1. 如果返回对象已存在，记入 `duplicate_candidates`
   2. 如果新建成功，记入 `new_candidates`

实现时注意：

1. 现有 `create_or_get_discovered_source_candidate()` 仅返回对象，不直接告诉调用方是否新建。
2. 因此建议在 `ISS-037` 中顺手小幅扩展该 service，改成返回 `(candidate, created)`，或者新增一个 discovery 专用包装函数。
3. 优先选择“小改已有 service 并补测试”，避免在 discovery 侧用脆弱方式猜测是否新建。

### 5. 任务审计与摘要实现

1. 在 discovery service 中为每个关键阶段调用 `append_task_event()`。
2. 保持事件粒度适中：
   1. 每个 seed 至少有 `fetch_seed_page`、`extract_links`、`complete_seed`
   2. 每个新候选不必强制单独写事件，避免事件风暴；可按 seed 聚合写 `persist_candidate`
3. `task_run.output_summary` 最终写入聚合结果。
4. 无候选但 seed 成功时，明确输出：
   1. `candidate_count = 0`
   2. `seed_succeeded > 0`

### 6. API 接入实现

1. 在 `router.py` 新增请求/响应模型。
2. 仿照现有 crawl API 的测试与错误处理风格实现 endpoint。
3. 接口命名保持开发期风格，不混入正式运营 API。

## 数据迁移顺序

本 issue 默认不做数据库迁移。

若实现过程中发现必须补字段或索引：

1. 优先回退设计，检查是否可通过现有 `metadata` 字段承载。
2. 只有在确实无法满足需求时才新增 migration。
3. 若发生该情况，必须在实现阶段同步更新：
   1. migration
   2. model
   3. migration test
   4. technical design 文档

## API 实现顺序

1. 先完成 service 层与 queue 层。
2. 再接入 `router.py`。
3. 最后补 API 测试。

原因：

1. API 只是薄层，不应先行锁死实现细节。
2. 先有 service 测试，API 层只需验证状态码、提交、回滚和返回结构。

## 测试实现顺序

### 1. parser 测试先行

先新增：

1. `backend/tests/test_source_discovery_parsers.py`
2. `backend/tests/fixtures/discovery/*.html`

先锁定：

1. 链接提取数量
2. 过滤行为
3. 关键字命中结果
4. `source_type_guess`

### 2. service 测试第二层

新增 `backend/tests/test_source_discovery_service.py`，参考 `test_job_crawling_service.py` 的 fake session 风格。

重点覆盖：

1. 成功入池
2. 重复链接去重
3. 单 seed 失败继续
4. 全 seed 失败报错
5. 无候选成功
6. `max_candidates` 截断
7. `task_run` / `task_event` 状态更新

### 3. API 测试第三层

新增 `backend/tests/test_source_discovery_api.py`，参考 `test_job_crawling_api.py`。

重点覆盖：

1. 正常入队返回 `200`
2. 输入非法返回 `400`
3. 队列不可用返回 `503`

## 手工验证路径

实现完成后按以下顺序验证：

1. 运行 parser 测试：
   1. `pytest backend/tests/test_source_discovery_parsers.py`
2. 运行 discovery service 测试：
   1. `pytest backend/tests/test_source_discovery_service.py`
3. 运行 discovery API 测试：
   1. `pytest backend/tests/test_source_discovery_api.py`
4. 回归已有关联测试：
   1. `pytest backend/tests/test_discovered_source_service.py`
   2. `pytest backend/tests/test_job_crawling_service.py`
   3. `pytest backend/tests/test_job_crawling_api.py`
5. 如依赖声明有变化，再补：
   1. `pytest backend/tests/test_migrations.py`

若本地可启动 worker，再补一个手工请求验证：

1. 调用 `POST /dev/source-discovery/run`
2. 使用 fixture 或 mock 网络响应驱动 worker 执行
3. 检查：
   1. `task_runs`
   2. `task_events`
   3. `discovered_source_candidates`

## 风险与约束

1. `selectolax`、`w3lib`、`tldextract` 若尚未安装，代码实现前需要先确认依赖声明位置，避免中途卡在导入错误。
2. 现有 `create_or_get_discovered_source_candidate()` 不返回 created 标识，这会影响 discovery 统计准确性，应在实现早期先解决。
3. `source-discovery` 新队列若没有对应 worker，API 虽可成功入队，但运行验证会卡住；需要在最终验证说明中诚实记录。
4. 关键词规则过宽会引入噪音，过窄会漏候选；首版以保守为先，宁可少抓，不直接放大噪声。
5. 不要把 discovery service 设计成复用 `crawl_job_source()` 的 RawJob 逻辑。两者共享的是任务编排结构，不是数据输出目标。

## 交付后的进入代码顺序建议

1. 先落 parser 和 fixture。
2. 再改 `discovered_source_service.py` 以支持 created 统计。
3. 再实现 `discovery.py` 与 `discovery_queue.py`。
4. 再加 `router.py`。
5. 最后跑测试、修正回归、整理 handoff。
