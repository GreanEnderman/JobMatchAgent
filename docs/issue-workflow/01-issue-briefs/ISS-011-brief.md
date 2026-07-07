# ISS-011 Issue Brief：实现职位状态维护

## 1. Issue ID 与标题
- Issue ID：`ISS-011`
- 标题：实现职位状态维护

## 2. 来源参考
- `docs/base/Issues.md`
- `docs/base/ModuleRequirements.md`
- `docs/issue-workflow/01-issue-briefs/ISS-008-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-008-technical-design.md`
- `docs/issue-workflow/02-technical-designs/ISS-033-foundation-design.md`
- `backend/app/models/enums.py`
- `backend/app/models/jobs.py`
- `backend/app/recommendations/candidates.py`
- `backend/app/jobs/router.py`
- `backend/tests/test_recommendation_candidate_filter.py`

## 3. 问题陈述

当前仓库已经具备职位状态相关的部分基础，但还没有形成“状态持续维护”的完整闭环：

1. `Job.status` 已定义 `recruiting`、`closing_soon`、`closed`、`offline`、`abnormal`、`pending_review` 等状态，说明数据模型边界已经预留。
2. `Job.deadline`、`Job.source_url`、`JobSource.status`、`RawJob.fetch_status`、`RawJob.error_message` 等字段也已存在，具备判定截止、来源异常和人工上下架所需的大部分输入信号。
3. 推荐候选过滤已经排除了 `closed` 职位，测试集中也已有 “closed job 不进入 recommendation candidates” 的负向样例。

但目前缺失的是“状态从信号到落库再到消费过滤”的持续治理能力：

1. 没有定时扫描任务按 `deadline` 把职位从 `recruiting` 自动推进到 `closing_soon` 或 `closed`。
2. 没有一个统一规则把“来源失效、抓取异常、长期不可达”等采集异常折算为职位侧可消费的 `abnormal` 状态。
3. 没有明确的运营手动上架 / 下架能力边界，无法把人工决策稳定写回 `Job.status`。
4. 列表展示和推荐过滤还没有统一声明“哪些状态必须彻底排除”，容易出现过期职位继续展示或被推荐。

如果不完成本 issue，系统会停留在“职位可以入库，但状态不会随着时间、来源健康度和运营动作自动演进”的状态，导致：

1. 已截止职位继续留在学生可见列表或推荐候选集合中。
2. 即将截止职位无法被提醒模块稳定识别。
3. 来源已失效的职位仍被当成正常招聘职位处理。
4. 运营手动下架无法形成对推荐与展示的强约束。

## 4. 用户 / 系统价值

1. 对学生端：减少过期、失效、已下架职位曝光，提升职位列表和推荐结果可信度。
2. 对提醒链路：为 `closing_soon` 提供稳定状态来源，支持后续“即将截止提醒”。
3. 对运营侧：提供手动上下架控制权，并让人工操作能立即影响展示与推荐。
4. 对采集治理：把来源异常从“抓取层错误”沉淀为“职位层可消费状态”，方便异常排查与恢复。
5. 对推荐系统：明确把 `closed`、`offline` 等不可投递职位挡在候选集合之外，减少无效推荐。

## 5. In Scope

1. 定义并实现基于 `deadline` 的职位状态推进规则：
   - 截止时间已过 -> `closed`
   - 截止时间临近 -> `closing_soon`
2. 设计并实现定时任务或等价扫描入口，批量维护职位状态。
3. 设计来源异常判定入口，把采集来源失效映射为职位 `abnormal`。
4. 提供运营手动上架 / 下架能力，至少覆盖 `recruiting` 与 `offline` 的人工切换。
5. 明确并实现推荐候选集合、学生列表展示对职位状态的过滤规则。
6. 复用 `ISS-033` 的任务状态 / 审计基础记录扫描任务执行、失败摘要和人工状态变更。
7. 为后续提醒模块提供可直接识别的 `closing_soon` 状态。

## 6. Out Of Scope

1. 不在本 issue 内实现完整的运营后台页面；如果当前仓库仍以开发态接口为主，可先交付后端服务与 API 边界。
2. 不重做 `ISS-008` 的职位标准化、去重、多来源归并逻辑。
3. 不实现复杂的来源质量评分体系；首期只覆盖“来源失效/异常 -> 职位异常”的最小闭环。
4. 不扩展提醒模块本身的发送编排；本 issue 只保证它能识别 `closing_soon`。
5. 不实现职位恢复推荐后的重新排序策略；本 issue 只控制能否进入候选集合。

## 7. 依赖

1. `ISS-008`
   - 已建立 `Job`、`RawJob`、`JobSource`、`deadline`、`status` 等职位主数据基础。
2. `ISS-033`
   - 已建立 `task_runs`、`task_events`、`review_audit_logs`、`ai_call_logs` 等任务状态和审计底座，可复用于定时状态扫描与人工操作追踪。

## 8. 验收标准

1. 截止时间已过的职位自动变为 `closed`。
2. 即将截止职位可被提醒模块识别。
3. 已下架职位不在学生列表展示。
4. 手动下架后不会被推荐。

补充验收解释：

1. “自动变为 `closed`” 不应依赖重新抓取或重新标准化单条职位，必须存在独立的状态维护入口。
2. “可被提醒模块识别” 代表 `closing_soon` 必须成为稳定、可查询、可测试的职位状态，而不是临时运行时判断。
3. “不在学生列表展示” 与 “不会被推荐” 需要分别在列表查询路径和推荐候选路径上落地过滤，而不是只改其中一个。

## 9. 风险与开放问题

1. “即将截止” 的时间窗口尚未在 issue 文本中明确，例如 24 小时、72 小时或 7 天；Step 2 需要结合现有提醒需求确定统一阈值。
2. 手动下架后，若后续定时任务继续按 `deadline` 自动改写状态，可能覆盖运营决策；需要在设计中明确人工状态优先级。
3. 来源异常是以 `JobSource.status`、最近抓取失败、连续失败次数，还是 `RawJob.fetch_status` / `error_message` 为准，目前边界尚未收敛。
4. 若同一职位存在多来源映射，来源异常应影响单条 source mapping 还是整个 `Job`，需要结合现有 `JobSourceMapping` 关系做审慎设计。
5. 学生列表的正式查询入口当前未完全显式化；Step 2 需要确认现阶段先落到哪个 query/service 边界上，避免只修改 `/dev/jobs` 而漏掉真实消费路径。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. 职位状态状态机与优先级，特别是 `manual offline`、`closed`、`abnormal`、`closing_soon` 之间谁覆盖谁。
2. 定时扫描任务的触发方式、批处理策略、幂等性、失败重试和审计记录。
3. 来源异常的最小判定规则，以及它如何从 `JobSource` / `RawJob` 信号映射到 `Job.status`。
4. 手动上下架的服务边界、API 入口和审计要求。
5. 学生列表与推荐候选集合的统一过滤规则，以及对应测试矩阵。
