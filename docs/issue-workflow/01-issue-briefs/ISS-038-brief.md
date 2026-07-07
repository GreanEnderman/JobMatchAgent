# ISS-038 实现候选来源自动验证任务 Issue Brief

## 来源引用

- `docs/issues/auto-source-discovery/ISS-038-source-candidate-validation-task.md`
- `docs/issues/auto-source-discovery/ISS-037-source-discovery-task.md`
- `docs/issues/auto-source-discovery/ISS-036-discovered-source-candidate-model.md`
- `docs/issues/auto-source-discovery/README.md`
- `docs/issues/auto-source-discovery/frontend-design.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/TechSelection.md`
- `docs/base/Architecture.md`

## Issue 类型判断

`ISS-038` 属于 Data pipeline / async task，采用 Standard Gated Workflow，并在后续 Technical Design 中重点展开任务触发、输入输出、失败状态、重试与幂等、审计日志和人工恢复路径。

## 问题说明

`ISS-037` 已经把自动发现得到的候选来源写入 `DiscoveredSourceCandidate`，但这些候选仍然只是“疑似职位来源”。如果系统不能自动判断候选页面是否可访问、是否确实与招聘相关、是否能提取到职位链接或样本职位详情，运营侧就只能人工逐条打开判断，候选池会很快积累噪音，无法形成稳定闭环。

`ISS-038` 的目标是在正式 `JobSource` 转换之前，增加一个受控的自动验证任务，对候选来源做静态页面层面的可信度判断，并把验证结果只回写到候选池和 `task_runs` / `task_events`，而不是提前污染 `JobSource` 或 `RawJob` 正式链路。

## 用户或系统价值

1. 让候选来源池从“仅发现”升级为“发现后可自动筛噪”，降低运营人工审核成本。
2. 为 `ISS-039` 的运营审核与转正式来源流程提供更可靠的 `confidence_score`、`sample_job_count` 和失败原因。
3. 保持“先候选池，后正式来源”的治理边界，避免低质量来源直接进入 `JobSource` 和 `RawJob`。
4. 为后续 `ISS-041`、`ISS-042`、`ISS-044` 的抓取增强和 AI 辅助识别保留干净的前置验证层。

## 范围内

1. 新增候选来源自动验证任务，并接入现有异步任务体系。
2. 对候选页面执行可访问性判断，包括 HTTP 成功、非空页面、基础内容可读性。
3. 对候选页面执行职位相关性判断，至少覆盖标题、正文关键词和链接结构信号。
4. 尝试提取职位链接样本，并进一步抽样获取 1 到 3 条职位详情样本。
5. 基于可访问性、页面相关性、链接结构、样本详情、来源可信度等维度计算 `confidence_score`。
6. 更新 `validation_status`、`sample_job_count`、`last_checked_at`、`rejection_reason`，并按规则把候选状态推进到 `pending_review` 或 `rejected`。
7. 把任务运行状态、关键步骤、降级原因和失败原因写入 `task_events`。
8. 在本阶段接入并使用 `selectolax`、`trafilatura`、`extruct`，并复用 `ISS-036` 的 URL/domain helper。
9. 增加不依赖真实外站的测试，覆盖高分候选、低分候选、网络失败、无职位链接、重复验证，以及 `trafilatura` / `extruct` 成功与降级场景。

## 范围外

1. 不创建正式 `JobSource`，也不绑定转换动作；这属于 `ISS-039`。
2. 不写入 `RawJob`，也不调用正式 `crawl_job_source()` 链路。
3. 不接入 `LLM` 做候选判断或字段抽取；这属于 `ISS-044`。
4. 不处理登录页、验证码页、付费页或强反爬来源的绕过方案，只做识别和拒绝。
5. 不引入 `Playwright`、`Crawl4AI`、`Firecrawl` 等动态抓取或 AI 抓取框架；动态页面兜底属于 `ISS-042`。
6. 不实现运营页面，只提供后端任务和数据回写能力。

## 依赖

1. `ISS-036`：提供 `DiscoveredSourceCandidate` 模型、状态字段、URL/domain 归一化 helper 和基础 service/repository。
2. `ISS-037`：提供候选来源入池和异步任务接入模式，作为验证任务的上游输入。
3. `ISS-005`：提供现有抓取能力与页面处理经验，便于复用 fetch / extract 边界，但不能直接复用正式入库链路。
4. `ISS-033`：提供 `task_runs` / `task_events` 任务状态与审计基础能力。
5. 现有 `Redis + RQ` 异步任务基础设施和 `httpx` 静态页面请求能力。

## 验收标准

1. 候选 `url` 可访问且能够提取职位样本时，候选状态更新为 `pending_review`。
2. 候选 `url` 不可访问、非 HTML、登录页或验证码页时，候选状态更新为 `rejected`，并记录明确 `rejection_reason`。
3. 验证任务会更新 `confidence_score`、`sample_job_count`、`last_checked_at`、`validation_status`。
4. 验证结果不会创建 `JobSource`，不会写入 `RawJob`。
5. 任务运行状态、关键步骤和错误信息会写入 `task_events`。
6. 测试覆盖高分候选、低分候选、网络失败、无职位链接、重复验证场景。
7. 测试覆盖 `trafilatura` 正文提取成功与失败降级，以及 `extruct` 结构化数据提取成功与失败降级。

## 风险与未决问题

1. 评分维度和阈值已经在 issue 中给出首版建议，但各维度的具体加减分规则仍需在 Technical Design 中细化，否则测试和运营口径容易不一致。
2. “可提取职位链接”与“可提取职位详情”可能需要不同的验证路径，Technical Design 需要明确先列表页、后详情页的分层策略，避免把所有候选都按详情页处理。
3. `trafilatura` 和 `extruct` 是增强工具而不是硬依赖，必须明确它们失败时的降级路径、日志字段和不失败条件。
4. 重复验证时是否总是覆盖旧结果、是否需要保留最近一次验证摘要、是否允许人工触发重新验证，需与 `ISS-039` 的运营动作保持一致。
5. 现有系统虽然有抓取能力，但本 issue 不能误入正式抓取边界；Technical Design 需要明确哪些 fetch / parse 能复用，哪些 `RawJob` 相关逻辑必须隔离。
6. 登录页、验证码页、非 HTML 响应的识别规则如果定义过宽或过窄，都会影响误判率，需要在设计阶段确定保守且可测试的判定标准。

## 推荐下一步

进入 Step 2 Technical Design，重点细化以下内容：

1. 验证任务入口、触发方式、输入参数和重复执行策略。
2. 页面抓取、结构化数据提取、正文提取、链接抽样、详情抽样的执行顺序。
3. `confidence_score` 的评分算法、状态推进规则和 `rejection_reason` 枚举/格式。
4. `task_events` 的事件模型、降级日志和人工恢复路径。
5. 幂等、重试、异常隔离和测试夹具设计。
