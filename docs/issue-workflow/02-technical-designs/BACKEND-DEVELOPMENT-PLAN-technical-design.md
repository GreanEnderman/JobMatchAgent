# 后端开发方案技术设计

## 1. 设计目标

本方案参考 `docs/base/PRD.md`、`docs/base/Story.md`、`docs/base/Architecture.md`、`docs/base/ModuleRequirements.md`、`docs/base/TechSelection.md`，结合 `frontend/app/match` 当前页面逻辑和 `vendor/career-ops/_mine` 中的抽取、数据库/API、规则评分设计，定义 JobMatchAgent 后端的下一阶段开发方案。

后端目标不是重建一个泛化招聘系统，而是支撑当前前端的职位匹配闭环：

1. 学生输入求职描述、补充偏好或重置画像。
2. 学生上传或粘贴简历，并确认解析结果。
3. 系统基于标准职位库生成可解释推荐。
4. 学生查看推荐列表、推荐详情、暂存、投递、忽略。
5. 后端记录反馈，并触发后续推荐优化和站内提醒。

## 2. 当前仓库判断

### 2.1 已有后端基础

`v1.0/backend` 已经是 FastAPI + SQLAlchemy + Alembic 的 Python 后端，且已有较多基础能力：

1. `app/jobs/` 已包含职位来源、采集、RawJob、JD 解析、清洗、标准化、去重、状态维护、来源发现和来源验证。
2. `app/students/` 已包含学生求职偏好、简历文本提交、画像确认和画像更新。
3. `app/recommendations/` 已包含候选筛选、规则评分、推荐结果存储、推荐列表/详情和反馈记录。
4. `app/tasks/` 与 `app/core/observability.py` 已有任务状态和日志基础。
5. 测试目录已覆盖 job API、采集、清洗、去重、状态维护、学生画像、推荐候选、推荐评分等方向。

因此后续不应重写架构，而应在现有模块化单体上补齐产品化 API、前端真实数据契约、异步任务闭环、评分解释增强和站内提醒。

### 2.2 前端当前逻辑

`frontend/app/match/runtime.ts` 已通过 `NEXT_PUBLIC_MATCH_FLOW_MODE` 区分 `mock` 与 `real`。当前页面主要依赖 mock 数据：

1. `/match/profile/input`：自然语言介绍、补充信息、重置画像。
2. `/match/profile/resume`：简历补充、保存、校验提示。
3. `/match/recommendations/loading`：推荐计算中状态。
4. `/match/recommendations`：推荐列表、空状态、错误状态、调整信息 sheet、重置 modal。
5. `/match/recommendations/[recommendationId]`：推荐详情、投递、暂存、已过期状态。

后端开发必须优先提供这些页面切换到 `real` 模式所需的 API，而不是先扩展运营后台或企业端。

### 2.3 vendor 可复用内容

`vendor/career-ops/_mine` 中对可迁移内容的判断适用于本项目：

1. 可复用为代码或逻辑参考：多来源 discovery/provider 思路、RawJob/NormalizedJob 分离、去重、多来源映射、规则评分。
2. 不应迁移为运行时核心：CLI 参数、Markdown/TSV 文件状态、modes prompt、PDF/报告生成、单用户本地工作流。
3. 规则评分应作为非 LLM 的稳定底座，LLM 只用于解析、解释增强或后续 rerank。

当前 Python 后端已经实现部分规则评分，但仍比 `05-rule-based-scoring-spec.md` 简化；后续应逐步补齐 score breakdown、penalties、hard reject、matched skills、missing must-have skills 等可审计字段。

## 3. 后端总体架构

继续采用模块化单体：

```text
Frontend Next.js
  -> FastAPI API layer
    -> students / jobs / recommendations / notifications / operations
      -> SQLAlchemy domain services
        -> PostgreSQL
        -> Redis + RQ
        -> OpenAI capability functions
```

核心边界：

1. 数据库是事实来源，AI 输出必须落库并可审计。
2. `RawJob` 与 `Job` 分离，原始来源可追溯。
3. `StudentPreference` 与 `StudentProfile` 分离，主观意愿和客观能力分别维护。
4. 候选筛选与推荐排序分离，前者决定能不能推荐，后者决定排第几和为什么。
5. 推荐结果必须保存解释，不允许只返回分数。
6. 前端工作台只调用 API 和记录反馈，不承载推荐算法。

## 4. 优先补齐的产品 API

### 4.1 学生匹配会话 API

新增或包装一个面向前端的 match flow API 层，建议前缀：

```text
/api/match/...
```

也可以直接用现有 FastAPI 前缀：

```text
/student/...
/student/recommendations/...
```

为了减少前端耦合，推荐在后端增加 BFF 风格响应 DTO，专门对齐 `frontend/app/match/data.ts` 的展示结构。

#### API 建议

```text
POST /student/match-intents
GET /student/match-intents/latest
POST /student/match-intents/{id}/confirm
POST /student/match/reset
```

职责：

1. 接收自然语言输入，例如目标城市、岗位方向、薪资、背景描述。
2. 解析或保存为 `StudentPreference`、`StudentProfile` 的待确认字段。
3. 触发推荐重算任务。
4. 支持补充信息和重置画像。

首期可以先用规则抽取，不强依赖 LLM；自然语言原文必须保存，结构化结果允许学生后续修正。

### 4.2 简历 API

现有：

```text
POST /student/resume-submissions/text
GET /student/resume-submissions/latest
POST /student/profile/confirm
PUT /student/profile
```

需要补齐：

```text
POST /student/resume-submissions/file
POST /student/resume-submissions/{id}/parse
GET /student/resume-submissions/{id}/review
```

职责：

1. 支持前端上传文件和粘贴文本两种路径。
2. 解析结果需要包含字段置信度、缺失字段和前端校验提示。
3. 学生确认后生成 `StudentProfile`，再触发推荐重算。

### 4.3 推荐列表与详情 API

现有：

```text
POST /student/recommendations/recalculate
GET /student/recommendations
GET /student/recommendations/{recommendation_id}
POST /student/recommendations/{recommendation_id}/feedback
```

需要增强响应字段以直接支持前端：

```text
RecommendationListItem
- id
- title
- company
- city
- district
- salary
- score
- score_label
- level
- reasons
- missing_requirements
- risk_warnings
- tags
- deadline_status
- saved
- applied
- ignored

RecommendationDetail
- recommendation
- job
- company
- recommendation_cards
- requirements
- work_content
- ideal_profile
- apply_method
- primary_action
```

反馈 action 建议固定为：

```text
saved
unsaved
ignored
applied_marked
clicked
viewed
notification_clicked
```

前端 `saved`、`applied`、`expired` 状态应由后端推荐详情返回，不应依赖 query string 模拟。

### 4.4 真实 loading 状态 API

前端有 loading 页面，后端需要任务状态：

```text
GET /student/recommendation-runs/{task_run_id}
```

返回：

```text
status: queued | running | succeeded | failed
candidate_count
eligible_count
recommended_count
high_match_count
error_message
next_href
```

现有 `TaskRun` 和 `create_recommendation_run_log` 可复用。

### 4.5 职位库 API

现有 `/dev/jobs` 已提供丰富运营/开发接口，但真实产品接口不应长期挂在 `/dev` 下。建议新增：

```text
GET /jobs
GET /jobs/{job_id}
GET /jobs/facets
```

职责：

1. 学生侧只返回可展示职位，不暴露异常、下架、重复主记录之外的数据。
2. 运营侧保留 `/operations/jobs` 或继续整理 `/dev/jobs` 为内部接口。

## 5. 数据模型补齐

### 5.1 学生侧

现有 `StudentPreference`、`StudentProfile`、`ResumeSubmission` 可继续使用。建议补充：

1. `MatchIntent`：保存自然语言输入、模式、解析状态、解析结果。
2. `ResumeSubmission` 增加文件路径、mime type、storage key、text extraction status。
3. `StudentProfile` 增加 `profile_source`、`profile_readiness`、`last_recalculated_at`。
4. `StudentPreference` 的 `job_type_preference` 与 `target_job_types` 需要统一口径，避免筛选时双源冲突。

### 5.2 推荐侧

现有 `Recommendation` 应增加或拆表保存更完整的评分审计：

1. `score_breakdown` JSONB：技能、城市、行业、岗位、时间、反馈等分项。
2. `matched_skills` JSONB。
3. `missing_skills` JSONB。
4. `penalties` JSONB。
5. `hard_reject` boolean。
6. `rank_position` integer。

这些字段来自 `vendor/career-ops/_mine/05-rule-based-scoring-spec.md`，可以分阶段迁移，不必一次性重构现有评分。

### 5.3 站内提醒

已有 `app/models/notifications.py`，下一步应确认并补齐：

```text
Notification
- student_account_id
- recommendation_id
- job_id
- type: high_match_new | closing_soon | enterprise_targeted
- title
- content
- channel: in_app
- read_status
- clicked_at
- dedupe_key
```

必须有唯一去重键，避免同一学生同一职位同一类型重复提醒。

## 6. 业务链路设计

### 6.1 职位数据链路

```text
JobSource
  -> crawl task
  -> RawJob
  -> JD parse
  -> NormalizedJob / parsed payload
  -> standardize
  -> Job
  -> dedup + source mapping
  -> status maintenance
  -> student-visible jobs
```

下一步重点：

1. 将 `/dev` 职位接口分层为产品 API 与运营 API。
2. 保留 RawJob 追溯和 source mapping。
3. 把来源发现、来源验证和采集任务接入运营后台，而不是暴露给学生端。

### 6.2 学生画像链路

```text
natural language input / resume text / resume file
  -> MatchIntent / ResumeSubmission
  -> parse result
  -> student review
  -> StudentPreference + StudentProfile
  -> recommendation recalculation task
```

原则：

1. 低置信度字段不作为强筛选。
2. 学生确认字段优先级高于 AI 解析字段。
3. 画像重置需要软删除或版本化，不能直接丢失审计。

### 6.3 推荐链路

```text
StudentPreference + StudentProfile
  -> list_student_visible_jobs
  -> candidate filter
  -> rule scoring
  -> explanation
  -> Recommendation
  -> frontend list/detail
  -> feedback
```

下一步重点：

1. 将当前简化 scoring 升级为可审计 score breakdown。
2. 支持推荐详情展示“推荐卡片、要求、风险、建议动作”。
3. 反馈事件影响列表状态：忽略默认隐藏，收藏和已投递可筛选。

### 6.4 站内提醒链路

```text
Recommendation created/updated
  -> high_match_new detector
  -> closing_soon detector
  -> Notification
  -> student notification API
  -> notification_clicked feedback
```

首期不做微信推送，只在 `Notification.channel = in_app` 保留边界。

## 7. 开发批次

### 批次 1：前端 real mode 对接最小闭环

目标：让 `frontend/app/match` 不再依赖 mock 数据完成主流程。

后端任务：

1. 增加 match flow DTO，统一推荐列表和详情响应。
2. 增加自然语言输入保存接口。
3. 增强推荐重算任务状态 API。
4. 增强反馈 API，覆盖暂存、投递、忽略、点击、曝光。
5. 增加前端所需 empty/error/expired 状态判断。

验收：

1. 输入资料后能触发推荐重算。
2. loading 页面能轮询任务状态。
3. 推荐列表显示真实推荐。
4. 推荐详情显示真实职位、公司、理由和风险。
5. 暂存和已投递状态来自数据库。

### 批次 2：简历文件与画像确认

目标：补齐 MVP 2 中“上传简历、解析、确认、生成画像”的真实路径。

后端任务：

1. 文件上传 API。
2. 文本抽取与解析状态。
3. 解析结果 review API。
4. 画像确认后触发推荐重算。
5. 简历权限校验。

验收：

1. 文件或文本都能创建 `ResumeSubmission`。
2. 解析结果能被学生修正。
3. 确认后更新 `StudentProfile`。
4. 推荐只读取确认字段和高置信度字段。

### 批次 3：评分引擎增强

目标：从“能排序”升级到“可解释、可审计、可稳定回归测试”。

后端任务：

1. 引入 score breakdown。
2. 引入 matched skills、missing must-have skills、penalties。
3. 引入 hard reject。
4. 记录 scoring version。
5. 为关键评分场景补单元测试。

验收：

1. 同一输入稳定输出同一分数。
2. 每条推荐都有分项分、理由、缺口、风险。
3. 已截止、重复、异常、硬性排除职位不会进入推荐主列表。
4. 测试覆盖高匹配、低匹配、城市不符、技能缺口、已截止、重复职位。

### 批次 4：站内提醒

目标：完成 MVP 3 的站内触达。

后端任务：

1. Notification API。
2. 高匹配新增提醒任务。
3. 快截止提醒任务。
4. 去重键和已读状态。
5. 提醒点击反馈。

验收：

1. 新增高匹配推荐生成提醒。
2. 即将截止职位生成提醒。
3. 同一提醒不重复生成。
4. 点击提醒可进入对应推荐详情。

### 批次 5：运营 API 整理

目标：将 `/dev` 能力整理成可维护的运营后台接口。

后端任务：

1. `/operations/job-sources`。
2. `/operations/raw-jobs`。
3. `/operations/jobs`。
4. `/operations/source-candidates`。
5. `/operations/task-runs`。

验收：

1. 运营方能管理来源、触发采集、查看异常、处理重复和上下架。
2. 学生侧 API 不暴露运营字段。
3. 采集失败、解析失败、标准化失败都有可查看日志。

## 8. 测试与验证

每个批次至少补齐以下测试：

1. API schema 测试：请求/响应字段与前端契约一致。
2. 服务层单元测试：偏好、画像、候选筛选、评分、反馈状态。
3. 数据库集成测试：推荐 upsert、反馈事件、任务状态、提醒去重。
4. 端到端 fixture：学生画像 + 多个职位 + 推荐结果。
5. 回归测试：已截止、已下架、重复、信息异常职位不能进入推荐候选。

推荐命令：

```text
cd v1.0/backend
python -m pytest
python -m ruff check .
python -m mypy app tests
```

## 9. 主要风险

1. 当前前端 mock 文案偏“资深职场人”，而 PRD 聚焦学生/实习/校招；后端 API 应按 PRD 建模，前端 mock 数据后续需要同步调整。
2. `/dev` API 已经承载大量能力，如果直接给前端使用，会造成产品接口和运营接口混杂。
3. 当前规则评分较轻，需要逐步引入可审计字段，否则后续难以解释推荐错误。
4. 简历文件解析涉及隐私和权限，不能只用本地路径裸露文件。
5. 采集能力必须保持合规边界：不登录、不绕过限制、不采集不可追溯来源。

## 10. 建议下一步

优先进入“批次 1：前端 real mode 对接最小闭环”。这是当前收益最高的后端工作，因为它能把已完成的前端页面从静态演示切到真实业务流。

建议拆成三个实现 issue：

1. `MATCH-API-001`：推荐列表/详情 BFF 响应契约。
2. `MATCH-API-002`：match intent 输入、补充、重置与推荐重算任务状态。
3. `MATCH-API-003`：收藏、忽略、已投递、曝光、点击反馈闭环。
