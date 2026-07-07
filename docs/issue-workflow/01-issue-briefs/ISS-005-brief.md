# ISS-005 Issue Brief：实现原始职位采集任务
## 1. Issue 信息

- Issue ID：`ISS-005`
- 标题：实现原始职位采集任务
- 类型：Data pipeline / async task
- 模块：`M05` 原始职位采集模块
- MVP 阶段：MVP 1
- 优先级：P0
- 依赖：`ISS-004`、`ISS-033`

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`
- `docs/issue-workflow/01-issue-briefs/ISS-004-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-004-technical-design.md`
- `docs/issue-workflow/02-technical-designs/ISS-033-foundation-design.md`
- `backend/app/models/jobs.py`
- `backend/app/jobs/service.py`
- `backend/app/tasks/service.py`

## 3. 问题陈述

当前仓库已经具备两个关键前提：

1. `ISS-004` 已经建立 `JobSource` 的配置管理能力，并明确后续采集任务必须复用 `list_active_job_sources_for_crawling()` 或等价封装，而不是绕过服务层直接查询 `job_sources`。
2. `ISS-033` 已经建立 `task_runs`、`task_events` 及统一任务状态服务，为异步任务的状态追踪、错误摘要和人工排障提供了底座。

但系统仍缺少把“已启用来源”真正转化为 `RawJob` 数据的执行链路。也就是说，来源虽然可以被创建、启用、停用，却还没有一种受控方式去：

1. 手动触发某个来源的采集任务。
2. 按来源类型选择静态 HTTP 抓取或动态 Playwright 抓取。
3. 从列表页抽取职位链接，再进入详情页抓取原始标题、原始描述、来源 URL、采集时间等字段。
4. 在采集失败时留下任务状态和错误原因，方便运营或开发排查。

如果不先完成 `ISS-005`，后续 `ISS-006` 的 RawJob 存储追溯虽然有表结构，但没有稳定生产入口；`ISS-007`、`ISS-008` 也缺少真实的上游原始职位输入。

## 4. 用户或系统价值

1. 让系统能从已配置、已启用的公共来源稳定产出 `RawJob`，为后续解析、清洗和推荐链路提供真实输入。
2. 把采集入口限制在受控的 `JobSource` 集合内，避免脚本式散落抓取和不可追溯的数据来源。
3. 让静态页面与动态页面都能纳入同一条任务链路，减少首期来源接入的技术阻塞。
4. 让采集失败具备可见的任务状态、错误摘要和来源级最近错误信息，降低运维与排障成本。

## 5. 范围内

1. 支持针对单个启用来源手动触发采集任务。
2. 采集入口必须复用 `ISS-004` 已提供的 active-source 约束，不处理已停用来源。
3. 任务执行基于 `Redis + RQ`。
4. 静态页面抓取使用 `httpx`，并配置合理超时。
5. 动态页面抓取使用 `Playwright`，并配置合理超时。
6. 支持“列表页 -> 详情页”的最小采集链路，而不是只抓取列表摘要。
7. 采集任务只写入 `RawJob`，不写入标准职位表 `Job`。
8. `RawJob` 至少包含 `raw_title`、`raw_description`、`source_url`、`fetched_at`，并与 `source_id` 建立关联。
9. 同步写入任务状态与任务事件，失败时记录 `error_reason`，并更新来源级 `last_run_at` / `last_error`。
10. 对不可登录、无需绕过限制的公开来源提供首期支持。

## 6. 范围外

1. 不处理需要登录、验证码、反爬绕过、受限会话或付费权限的来源。
2. 不实现定时调度器；本 issue 只覆盖手动触发和任务执行链路。
3. 不实现 `RawJob` 之后的 JD 解析、清洗、去重、标准职位入库或推荐重算。
4. 不实现通用可视化规则配置器，例如 CSS selector DSL、脚本化提取模板编辑器。
5. 不扩展到企业直发闭环、站内投递或需要浏览器账户态的复杂来源。

## 7. 依赖与前置条件

1. `ISS-004` 已完成来源配置管理、active-source 查询约束与来源状态字段。
2. `backend/app/jobs/service.py` 已提供 `list_active_job_sources_for_crawling(session)`，应作为采集前置校验的一部分。
3. `backend/app/models/jobs.py` 已定义 `RawJob`、`JobSource` 以及 `uq_raw_jobs_source_url` 唯一约束，技术设计需要明确如何处理重复抓取。
4. `ISS-033` 已提供 `create_task_run()`、`append_task_event()`、`mark_task_running()`、`mark_task_succeeded()`、`mark_task_failed()` 等任务观测基础。
5. `backend/pyproject.toml` 已包含 `httpx`，后续技术设计需要确认 `Playwright` 与 `RQ/Redis` 在当前仓库中的接入位置和测试策略。

## 8. 验收标准

1. 可以对一个启用来源手动触发采集。
2. 采集成功后产生 `RawJob` 记录。
3. `RawJob` 包含原始标题、原始描述、来源 URL、采集时间。
4. 采集失败时任务状态和错误原因可查看。

## 9. 风险与开放问题

1. 当前 `JobSource` 模型只有通用来源信息，还没有为不同网站预置“列表页/详情页提取规则”；技术设计需要明确首版如何在不扩大范围的前提下承载最小规则配置。
2. `RawJob` 有 `(source_id, source_url)` 唯一约束，技术设计需要决定重复抓取时是跳过、更新已有记录，还是记录为任务输出摘要但不报错。
3. `Playwright` 在本仓库尚未看到现成封装；技术设计需要明确浏览器生命周期、超时、资源释放和测试替身方案。
4. `Redis + RQ` 作为任务队列已在 issue 中确定，但仓库当前未见完整 worker 接入面；技术设计需要控制接入深度，避免把调度、监控和恢复机制一并吞进本 issue。
5. 公开来源的结构差异可能较大，若首版没有限定最小支持形态，容易把 issue 扩张成通用爬虫平台建设。
6. `ISS-033` 要求记录任务失败摘要，但不鼓励存储冗长原始页面或敏感内容；技术设计需要明确错误日志和 `raw_payload` 的脱敏边界。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. 手动触发入口放在什么 API / service / queue 边界。
2. `httpx` 抓取与 `Playwright` 抓取如何共用统一任务接口和状态记录。
3. 列表页抽取、详情页抓取、`RawJob` 持久化、重复 URL 处理的执行顺序。
4. `ISS-033` 的 `task_run` / `task_event` 如何覆盖 fetch、extract、persist、fail 等阶段。
5. `JobSource.last_run_at` 与 `last_error` 的更新策略。
6. 测试策略如何在不依赖真实外站的前提下覆盖 HTTP、Playwright 与失败路径。
