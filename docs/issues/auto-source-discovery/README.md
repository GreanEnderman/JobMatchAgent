# 自动来源发现与通用采集增强 Issue 拆分

## 1. 背景

当前项目已经具备 `JobSource` 管理、单来源手动抓取、`RawJob` 落库、JD 解析、清洗标准化、去重、状态维护以及基础运营页面。现有链路更接近“运营手工配置来源后触发采集”的模式。

本功能点的目标是在现有基础上继续开发，让系统从“手工配置来源”升级为“自动发现候选来源、自动验证、人工或策略确认后转为正式 `JobSource`，再进入正式采集与治理链路”。

## 2. 总体目标

建立一套可演进的职位来源自动发现与采集增强能力：

1. 系统可以基于关键词、种子站点、公司/学校名单自动发现候选职位来源。
2. 候选来源先进入 `DiscoveredSourceCandidate` 池，不直接污染正式 `JobSource`。
3. 系统可以自动验证候选来源是否可访问、是否像职位来源、是否能抽样得到职位链接或职位详情。
4. 运营可以审核候选来源，并将合格候选转为正式 `JobSource`。
5. 正式采集链路逐步支持规则、结构化数据、浏览器渲染和 AI 辅助抽取的混合策略。
6. 自动化结果必须有质量评分、失败原因、审计记录和人工恢复路径。

## 3. 设计原则

1. 先候选池，后正式来源：自动发现结果不得直接写入正式 `JobSource`。
2. 先验证，后抓取：候选来源必须经过可访问性、页面类型和样本职位验证。
3. 先人工兜底，后自动放权：首版以运营审核为主，后续再允许高置信来源自动激活。
4. 先结构，后智能：先补齐数据模型、任务状态、接口和页面，再接入 LLM。
5. 先最小闭环，后通用增强：先实现候选发现到 `JobSource` 的闭环，再增强抓取器。

## 4. 工具引入策略

本功能点应优先复用成熟开源工具，避免重复实现 URL 归一化、HTML 解析、正文抽取、结构化数据抽取和浏览器渲染等通用能力。

### 4.1 本阶段建议引入并完成接入

这些工具适合在 `ISS-036` 到 `ISS-038` 的最小闭环阶段引入，范围清晰、替换成本低，不会重塑当前 `FastAPI + RQ + JobSource + RawJob` 架构。

| 工具 | 用途 | 对应 issue |
| --- | --- | --- |
| `tldextract` | 解析和归一化 domain，支持候选来源去重和筛选 | ISS-036, ISS-037 |
| `w3lib` | URL canonicalization，减少重复候选和追踪参数噪音 | ISS-036, ISS-037 |
| `selectolax` | 快速 HTML 解析和链接提取 | ISS-037, ISS-038 |
| `trafilatura` | 网页正文抽取，用于页面相关性验证和后续 AI 输入清洗 | ISS-038 |
| `extruct` | 抽取 JSON-LD、Microdata、RDFa、OpenGraph 等结构化数据 | ISS-038 |

### 4.2 本阶段继续使用现有能力

| 能力 | 当前策略 | 对应 issue |
| --- | --- | --- |
| 静态页面请求 | 继续使用现有 `httpx` | ISS-037, ISS-038, ISS-041 |
| 异步任务 | 继续使用现有 `Redis + RQ` 与 `task_runs` / `task_events` | ISS-037, ISS-038 |
| 正式来源与职位存储 | 继续使用现有 `JobSource`、`RawJob`、`crawl_job_source()` 边界 | ISS-039, ISS-041 |

### 4.3 后续升级评估

这些工具或框架不建议在最小闭环阶段直接引入。它们适合在来源数量、动态页面比例、AI 抽取需求或采集规模明显上升后作为升级项评估。

| 工具 | 升级用途 | 建议阶段 |
| --- | --- | --- |
| `Playwright` | 动态页面浏览器渲染兜底 | ISS-042 |
| `Scrapy` | 大规模站点爬取、调度、去重、pipeline 框架 | ISS-041 后评估 |
| `Crawlee` | 统一 HTTP / browser crawler 与队列能力 | ISS-041 后评估 |
| `Crawl4AI` | LLM-friendly 页面抓取和 markdown/结构化输出 | ISS-044 |
| `Firecrawl` | 抓取到 markdown / JSON 的外部或自托管服务适配 | ISS-044 |
| `SearXNG` | 自托管 metasearch，用于候选来源发现 | ISS-040 后评估 |
| 外部搜索 API | 扩展候选来源发现覆盖面 | ISS-040 后评估 |

## 5. Issue 总览

| Issue | 标题 | 类型 | 优先级 | 依赖 |
| --- | --- | --- | --- | --- |
| ISS-036 | 建立候选职位来源池数据模型与状态机 | Data model / foundation | P0 | ISS-004, ISS-005, ISS-033 |
| ISS-037 | 实现候选来源发现任务 | Data pipeline / async task | P0 | ISS-036 |
| ISS-038 | 实现候选来源自动验证任务 | Data pipeline / async task | P0 | ISS-036, ISS-037, ISS-005 |
| ISS-039 | 实现候选来源运营审核与转正式来源 | Business feature | P0 | ISS-036, ISS-038, ISS-013 |
| ISS-040 | 实现来源发现种子与关键词配置 | Business feature / foundation | P1 | ISS-036, ISS-037 |
| ISS-041 | 重构采集器为混合抓取管线 | Data pipeline / refactor | P1 | ISS-005, ISS-038 |
| ISS-042 | 增加浏览器渲染抓取兜底能力 | Data pipeline / async task | P1 | ISS-041 |
| ISS-043 | 建立来源质量评分与健康度治理 | Cross-cutting foundation | P1 | ISS-036, ISS-038, ISS-039 |
| ISS-044 | 预留并接入 AI 辅助来源识别与字段抽取 | AI capability / data pipeline | P2 | ISS-041, ISS-043 |

## 6. 推荐实施顺序

1. `ISS-036`：先把候选池模型、状态、唯一约束和基础服务边界建好。
2. `ISS-037`：实现最小自动发现任务，先允许从配置好的 seed URLs 和 keywords 生成候选。
3. `ISS-038`：实现候选验证，让候选来源有 `confidence_score`、`sample_job_count` 和失败原因。
4. `ISS-039`：提供运营页面和转正式 `JobSource` 的动作，形成第一个完整闭环。
5. `ISS-040`：把发现入口从硬编码配置升级为可运营维护的种子与关键词配置。
6. `ISS-041`：在闭环稳定后重构采集器，让后续策略扩展不挤进 `crawling.py`。
7. `ISS-042`：增强动态页面抓取能力。
8. `ISS-043`：把来源质量和健康度纳入治理，避免自动化扩大低质量数据。
9. `ISS-044`：最后接入 AI 辅助识别，作为增强能力而不是第一版基础依赖。

## 7. 最小可交付闭环

最小闭环由 `ISS-036` 到 `ISS-039` 组成：

```text
候选来源池 -> 自动发现候选 -> 自动验证候选 -> 运营审核 -> 转正式 JobSource -> 进入现有抓取链路
```

该闭环完成后，即使尚未实现浏览器兜底、AI 抽取和完整质量治理，系统也已经可以减少运营从 0 手工录入来源的成本。

## 8. 后续进入代码前的文档策略

每个 issue 进入实现前，仍建议按现有 `docs/issue-workflow` 生成三类文档：

1. `01-issue-briefs/<issue-id>-brief.md`
2. `02-technical-designs/<issue-id>-technical-design.md`
3. `03-implementation-plans/<issue-id>-implementation-plan.md`

本目录中的文件用于产品级拆分和排期边界，不替代 code-ready technical design。

前端实现前应同时参考：

```text
docs/issues/auto-source-discovery/frontend-design.md
```
