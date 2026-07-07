# ISS-037 实现候选来源发现任务 Issue Brief

## 来源引用

- `docs/issues/auto-source-discovery/ISS-037-source-discovery-task.md`
- `docs/issues/auto-source-discovery/ISS-036-discovered-source-candidate-model.md`
- `docs/issues/auto-source-discovery/README.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/TechSelection.md`
- `docs/base/Architecture.md`

## Issue 类型判断

`ISS-037` 属于 Data pipeline / async task，采用 Standard Gated Workflow，并在后续技术设计中重点展开任务触发、输入输出、重试、失败状态、幂等性、审计日志和人工恢复路径。

## 问题说明

当前系统更接近“运营手工配置 `JobSource` 后再触发采集”的模式，来源扩展成本高，无法低成本补充公司官网、学校就业页和公开招聘页等新来源。若继续依赖人工从 0 收集 URL，会拖慢职位库扩展速度，也不利于后续验证、审核和正式来源转化闭环。

`ISS-037` 需要补齐最小可用的候选来源发现任务，让系统基于受控输入自动产出候选来源，并写入 `DiscoveredSourceCandidate`，同时把任务运行过程纳入 `task_runs` / `task_events` 审计链路。

## 用户或系统价值

1. 降低运营手工收集来源 URL 的工作量。
2. 为 `ISS-038` 自动验证任务提供稳定输入池。
3. 保持“先候选池，后正式来源”的质量控制边界，避免低质量来源直接进入 `JobSource`。
4. 提升职位来源扩展速度，同时保留来源可追溯、失败可定位、人工可恢复的治理能力。

## 范围内

1. 新增候选来源发现任务 service，并按异步任务边界接入现有任务系统。
2. 支持 `seed_urls` 输入，抓取 seed 页面并提取候选链接。
3. 支持 `keywords` 输入，首版至少记录发现上下文并形成任务入口，不直接接入真实搜索引擎。
4. 使用页面标题、链接文本和 URL path 关键字规则识别候选招聘页面。
5. 对候选 URL 做归一化、域名提取、重复过滤，并写入 `DiscoveredSourceCandidate`。
6. 为每条候选记录写入 `discovery_method`、`discovery_query`、`domain`、`source_type_guess` 等关键字段。
7. 记录任务运行状态、摘要、失败事件和最终候选数量到 `task_runs` / `task_events`。
8. 增加不依赖真实外站的测试，覆盖成功、重复、单 seed 失败、无候选四类场景。

## 范围外

1. 不接入真实搜索引擎 API、`SearXNG`、`SerpAPI` 或其他外部搜索服务。
2. 不接入 LLM 做候选页面判断或来源识别。
3. 不验证候选页面是否真的可以稳定抓到职位内容，该能力留给 `ISS-038`。
4. 不把候选直接转成正式 `JobSource`，该能力留给 `ISS-039`。
5. 不实现前端页面或运营配置界面。
6. 不引入浏览器渲染兜底或混合抓取框架，这些属于 `ISS-041` / `ISS-042` 后续范围。

## 依赖

1. `ISS-036`：提供 `DiscoveredSourceCandidate` 数据模型、状态机、URL/domain 归一化 helper 与基础 service/repository。
2. `ISS-033`：提供 `task_runs` / `task_events` 任务状态与审计基础能力。
3. 现有 `Redis + RQ` 异步任务基础设施：承载发现任务调度和执行。
4. 现有 `httpx` 抓取能力：用于首版静态页面请求。
5. 本阶段建议引入 `selectolax`、`w3lib`、`tldextract` 作为 HTML 解析、URL canonicalization 和 domain extraction 工具。

## 验收标准

1. 给定 fixture HTML，任务可以提取包含招聘相关关键字的链接。
2. 提取出的候选链接会经过统一归一化后写入 `DiscoveredSourceCandidate`。
3. 重复链接不会重复入库。
4. 每条候选记录都包含 `discovery_method`、`discovery_query`、`domain`、`source_type_guess`。
5. 单个 seed URL 抓取失败不会导致整次任务失败，失败会写入 `task_events`。
6. 整个任务即使未发现候选，也会以成功结束并记录 `candidate_count = 0`。
7. 任务状态、摘要和关键事件会写入 `task_runs` / `task_events`。
8. 测试覆盖成功、重复、单 seed 失败、无候选，以及 `selectolax` 链接提取、`w3lib` URL 归一化、`tldextract` 域名判断。

## 风险与未决问题

1. `docs/base/TechSelection.md` 当前总览写有 `httpx + Playwright`，但本 issue 首版只应走静态抓取路径，需要在技术设计中明确与浏览器渲染兜底的边界，避免超范围实现。
2. `keywords` 输入在首版不接真实搜索引擎，因此“关键词发现”更像任务上下文与后续扩展入口，需要在技术设计中明确其最小实现定义，避免验收口径不一致。
3. “可疑外链”与“同域链接”筛选规则如果过宽，可能引入噪音候选；如果过严，又可能漏掉真实招聘页，需要在技术设计中定义保守可测的判定规则。
4. `source_type_guess` 的推断规则尚未细化，需要结合现有 `JobSourceType` 设计一个首版可维护的映射。
5. 任务的幂等策略、重复执行行为和摘要字段结构需要在技术设计中具体化，否则后续验证与运营排障成本会偏高。

## 推荐下一步

进入 Step 2 Technical Design，重点细化以下内容：

1. 任务入口与参数结构。
2. seed 抓取、链接提取、候选筛选和入库流程。
3. 幂等与去重策略。
4. `task_runs` / `task_events` 审计事件模型。
5. 单 seed 失败与整任务成功的状态判定。
6. 测试夹具、mock 边界和验证清单。
