# ISS-005 Implementation Plan：实现原始职位采集任务
## 1. Issue 信息

- Issue ID：`ISS-005`
- 标题：实现原始职位采集任务
- 依据 brief：`docs/issue-workflow/01-issue-briefs/ISS-005-brief.md`
- 依据设计：`docs/issue-workflow/02-technical-designs/ISS-005-technical-design.md`

## 2. 实施目标

在不扩张到调度器、解析链路和运营后台增强功能的前提下，完成一个可手动触发、可入队、可执行、可产出 `RawJob`、可记录失败原因的最小采集闭环。实现顺序以“先锁定任务边界与测试，再落抓取与持久化，再补 API 接入和验证”为主。

## 3. 可能变更的文件与模块

后端已有文件：

- `backend/pyproject.toml`
- `backend/app/jobs/router.py`
- `backend/app/jobs/service.py`
- `backend/app/tasks/service.py`
- `backend/tests/test_job_source_api.py`
- `backend/tests/test_job_source_services.py`

后端新增文件：

- `backend/app/jobs/crawling.py`
- `backend/app/jobs/fetchers.py`
- `backend/app/jobs/parsers.py`
- `backend/app/jobs/queue.py`
- `backend/tests/test_job_crawling_service.py`
- `backend/tests/test_job_crawling_api.py`
- `backend/tests/test_job_fetchers.py`

说明：

1. 首期不新增 migration。
2. 首期不新增前端文件。
3. 首期实现范围聚焦后端采集与任务状态落点。

## 4. 构建顺序

1. 先补依赖与模块骨架，确保后续导入边界明确。
2. 先写 service 层测试，锁定 active-source 校验、任务状态、`RawJob` upsert 和错误回写。
3. 再写 fetcher 测试，锁定 `httpx` / `Playwright` 分流和超时行为。
4. 再实现 `crawling.py`、`fetchers.py`、`parsers.py`、`queue.py`。
5. 最后接入 `router.py` 的手动触发 API，并补 API 测试。

原因：

1. 当前仓库已经有清晰的 service / router 测试风格，先写测试能避免把采集逻辑直接写进路由。
2. `RQ`、`Playwright`、`httpx` 三类依赖一旦先接入，失败面会扩大；先锁服务契约更稳妥。

## 5. 依赖与运行时接入顺序

## 5.1 `backend/pyproject.toml`

先调整运行时依赖：

1. 把 `httpx` 从 `dev` 提升到主依赖。
2. 新增 `rq`。
3. 新增 `redis`。
4. 新增 `playwright`。

说明：

1. `ISS-005` 的生产代码直接依赖 `httpx`，不能只留在 dev extras。
2. `Playwright` 浏览器安装是环境层问题，不在本次 plan 里扩写自动安装逻辑。

## 5.2 `backend/app/jobs/queue.py`

建立最小队列适配层：

1. 新增 Redis 连接 helper。
2. 新增固定队列名 `job-crawling`。
3. 新增 `enqueue_crawl_job_source(source_id, task_run_id)`。
4. 新增 worker 入口 `run_crawl_job_source(source_id, task_run_id)`。

这里先只做“入队 + worker 调用服务”的薄封装，不把任务状态逻辑塞进队列适配层。

## 6. 服务实现顺序

## 6.1 `backend/tests/test_job_crawling_service.py`

先写 service 测试，覆盖以下行为：

1. active 来源可以创建 `task_run` 并成功入队。
2. inactive 来源触发时报 `source_inactive`。
3. metadata 缺少 `fetch_mode` 或 `list_url` 时报 `source_configuration_error`。
4. `http` 模式抓取列表和详情后创建新的 `RawJob`。
5. 已存在相同 `(source_id, source_url)` 时更新而不是创建重复记录。
6. 单条详情失败时，其他条目仍能成功落库。
7. 列表页抓不到职位链接时整次任务失败。
8. 成功时清空 `JobSource.last_error`。
9. 失败时写入 `JobSource.last_error`。
10. 成功和失败都更新 `JobSource.last_run_at`。

测试实现方式：

1. 延续 `test_job_source_services.py` 的 fake session 风格。
2. 用 monkeypatch 替换 fetcher 和 parser，避免依赖真实 HTML 页面与真实外网。
3. 验证 `tasks/service.py` 产出的 `task_run.status`、`task_event.sequence`、`output_summary`。

## 6.2 `backend/app/jobs/parsers.py`

在 service 测试约束确定后实现解析辅助层：

1. `normalize_source_url(base_url, href)`。
2. `extract_job_links(html, metadata, list_url)`。
3. `extract_job_detail(html, metadata, source_url)`。

首期实现策略：

1. 使用最轻量 HTML 解析路径，避免引入额外依赖。
2. 优先支持简单 selector 和回退逻辑。
3. 链接为空时明确抛出或返回空集合，由 service 层决定整次任务失败。

## 6.3 `backend/app/jobs/fetchers.py`

实现抓取层：

1. `resolve_fetch_mode(job_source)`。
2. `fetch_html_with_httpx(url, timeout=...)`。
3. `fetch_html_with_playwright(url, timeout=...)`。

顺序：

1. 先实现 `httpx`。
2. 再实现 `Playwright`。

原因：

1. 静态抓取闭环最短，适合先验证 service 设计。
2. Playwright 更容易带来资源释放和测试复杂度。

## 6.4 `backend/app/jobs/crawling.py`

这是核心实现文件，分四段落地：

1. 任务入队前校验：
   - 加载来源
   - 校验 `status == active`
   - 校验 metadata 最小配置
   - 创建 `task_run`
2. 列表页抓取：
   - 记录 `load_source`
   - 记录 `fetch_list`
   - 记录 `extract_links`
3. 详情页遍历与 `RawJob` upsert：
   - 记录 `fetch_detail`
   - 记录 `extract_detail`
   - 记录 `persist_raw_jobs`
4. 汇总与来源回写：
   - 更新 `last_run_at`
   - 成功清空 `last_error`
   - 失败写入 `last_error`
   - 更新 `task_run`

核心函数建议顺序：

1. `enqueue_job_source_crawl(session, source_id, trigger_source)`
2. `_validate_crawlable_source(source)`
3. `crawl_job_source(session, source_id, task_run_id)`
4. `_crawl_job_detail(...)`
5. `_upsert_raw_job(...)`
6. `_mark_source_success(...)`
7. `_mark_source_failure(...)`

## 6.5 `backend/app/jobs/service.py`

只补与采集边界直接相关的最小扩展，不把采集主逻辑塞进这里：

1. 复用 `get_job_source()` 和 `list_active_job_sources_for_crawling()`。
2. 新增一个轻量校验 helper，例如：
   - `ensure_job_source_is_active_for_crawling(source)`

原因：

1. `ISS-004` 已经把来源管理职责放在这里。
2. 采集 orchestration 仍放 `crawling.py` 更利于边界清晰。

## 7. API 实现顺序

## 7.1 `backend/tests/test_job_crawling_api.py`

先写 API 测试，覆盖：

1. `POST /dev/job-sources/{id}/crawl` 成功返回 `task_id`、`task_run_id`、`status`。
2. 来源不存在返回 `404`。
3. inactive 来源返回 `400`。
4. 队列不可用返回 `503`。

实现方式：

1. 延续 `test_job_source_api.py` 的 monkeypatch 风格。
2. patch `enqueue_job_source_crawl()`，不依赖真实 Redis。

## 7.2 `backend/app/jobs/router.py`

在现有 `JobSource` 路由旁新增：

1. `JobSourceCrawlRequest`
2. `JobSourceCrawlResponse`
3. `POST /dev/job-sources/{source_id}/crawl`

落地要求：

1. 成功时 `session.commit()`。
2. 失败时 `session.rollback()`。
3. service error 与 queue error 要映射到稳定 HTTP 状态码。

## 8. 测试实现顺序

## 8.1 `backend/tests/test_job_fetchers.py`

在 fetcher 实现后补测试：

1. `httpx` 被调用时显式带 timeout。
2. `fetch_mode=http` 走 HTTP fetcher。
3. `fetch_mode=playwright` 走 Playwright fetcher。
4. Playwright 失败时关闭 browser/page/context。

首期不做真实浏览器集成测试，统一用 monkeypatch / fake objects。

## 8.2 现有测试兼容修正

视实现需要，可能补充或轻微调整：

1. `backend/tests/test_job_source_api.py`
2. `backend/tests/test_job_source_services.py`

调整目标仅限：

1. 确保新增采集 helper 不破坏现有来源管理行为。
2. 保持已有 `ISS-004` 验证继续通过。

## 9. 验证顺序

## 9.1 开发中增量验证

建议每完成一段就跑对应测试：

1. 先跑 `backend/tests/test_job_crawling_service.py`
2. 再跑 `backend/tests/test_job_fetchers.py`
3. 再跑 `backend/tests/test_job_crawling_api.py`
4. 再回归：
   - `backend/tests/test_job_source_services.py`
   - `backend/tests/test_job_source_api.py`
   - `backend/tests/test_observability.py`

## 9.2 最终验证

完成后运行：

1. `pytest backend/tests/test_job_crawling_service.py backend/tests/test_job_fetchers.py backend/tests/test_job_crawling_api.py`
2. `pytest backend/tests/test_job_source_services.py backend/tests/test_job_source_api.py backend/tests/test_observability.py`
3. `pytest` 全量回归
4. `ruff check backend`
5. `mypy backend/app`

说明：

1. 如果 Playwright 环境未安装浏览器，测试应通过 mock 避开真实浏览器依赖。
2. 若全量 `pytest` 暴露历史不稳定项，需要在最终报告中明确是新增问题还是已有问题。

## 10. 手工验证路径

1. 准备一个 `active` 的 `JobSource`，附带最小 `source_metadata`。
2. 调用 `POST /dev/job-sources/{id}/crawl`。
3. 确认响应中返回 `task_id` 与 `task_run_id`。
4. 触发 worker 执行后，检查数据库中产生 `RawJob`。
5. 确认 `raw_title`、`raw_description`、`source_url`、`fetched_at` 已正确写入。
6. 模拟单条详情失败，确认其他职位仍能保存。
7. 模拟列表页失败，确认 `task_run.status=failed` 且 `JobSource.last_error` 可查看。

## 11. 风险与约束

1. `source_metadata` 规则首期较弱，实现时必须把错误提示写清楚，否则运营很难判断是配置问题还是站点问题。
2. `Playwright` 运行环境在 CI 或本地可能不完整，测试必须坚持 mock 化，否则验证成本会过高。
3. `RawJob` upsert 逻辑若直接分散在多个函数里，后续 `ISS-006` 很容易继续复制逻辑，建议尽早收口成单点 helper。
4. `RQ` 接入要保持最薄，不要顺手扩写任务查询、重试管理或调度器功能。

## 12. 手工执行建议

推荐实际编码顺序：

1. `backend/pyproject.toml`
2. `backend/tests/test_job_crawling_service.py`
3. `backend/app/jobs/parsers.py`
4. `backend/app/jobs/fetchers.py`
5. `backend/app/jobs/crawling.py`
6. `backend/app/jobs/queue.py`
7. `backend/tests/test_job_fetchers.py`
8. `backend/tests/test_job_crawling_api.py`
9. `backend/app/jobs/router.py`
10. 回归现有 tests + lint + mypy

## 13. 下一步

如批准进入实现，先在会话里输出一个 5-8 项执行清单，然后按本计划开始编码与验证。
