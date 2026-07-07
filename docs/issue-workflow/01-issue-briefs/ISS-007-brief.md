# ISS-007 Issue Brief：实现 JD 解析与标准字段抽取

## 1. Issue 信息

- Issue ID：`ISS-007`
- 标题：实现 JD 解析与标准字段抽取
- 类型：Data pipeline / async task
- 依赖：`ISS-006`、`ISS-033`
- 来源参考：
  - `docs/base/Issues.md`
  - `docs/base/ModuleRequirements.md`
  - `backend/app/models/jobs.py`
  - `backend/app/jobs/cleaning.py`
  - `docs/issue-workflow/01-issue-briefs/ISS-006-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-006-technical-design.md`
  - `docs/issue-workflow/02-technical-designs/ISS-033-foundation-design.md`

## 2. 问题陈述

当前仓库已经具备 `RawJob` 原始职位存储、`RawJob.parse_status` 状态字段、`Job` 标准职位主表以及首批清洗规则，但还没有把“输入一条 `RawJob`，输出一份可被后续清洗模块消费的结构化解析结果”落成独立能力。

现状的主要缺口有四类：

1. 缺少面向 JD 解析的统一输入输出边界，`RawJob` 与后续 `Job` 清洗之间仍存在空档。
2. 缺少规则解析 + `OpenAI Responses API` 的组合链路，无法稳定提取职位名称、公司、地点、类别、技能、学历、专业、薪资、截止时间、投递方式等字段。
3. 缺少 AI 输出结构校验与失败记录机制，尚不能保证解析结果可追溯、可审计、可回放。
4. 缺少“解析成功但信息不完整”与“解析失败 / 输出非法”的显式质量状态，不满足 MVP 对异常数据不可静默丢弃的要求。

如果本 issue 不落地，`ISS-008` 将缺少稳定的 `NormalizedJob` 或标准职位草稿输入，职位清洗、状态处理和后续推荐链路会继续依赖分散字段与隐式假设。

## 3. 系统价值

实现本 issue 后，系统将获得以下收益：

1. 把原始职位文本转成结构化中间结果，为 `ISS-008` 的标准化和入库提供统一入口。
2. 让 JD 解析过程具备字段级可解释性，便于运营排查缺字段、错字段和来源异常。
3. 让 AI 参与解析但不直接主导最终入库，先通过 schema 校验、质量状态和清洗流程把风险收口。
4. 与 `ISS-033` 的任务状态和 AI 调用审计衔接，满足后续失败回查和人工恢复需要。

## 4. In Scope

本 issue 首期应覆盖以下范围：

1. 提供针对单条 `RawJob` 的 JD 解析能力函数或服务边界。
2. 优先从 `raw_title`、`raw_company`、`raw_location`、`raw_description`、`raw_requirements`、`raw_apply_method`、`snapshot_text`、`raw_payload` 中提取结构化字段。
3. 提取至少以下字段：
   - `title`
   - `company_name`
   - `location` 或可拆分地点字段
   - `job_category`
   - `skills`
   - `education_requirement`
   - `major_requirement`
   - `salary_*` 或 `salary_text`
   - `deadline`
   - `apply_method`
4. 输出字段置信度、低置信度标记，或字段完整度摘要。
5. AI 参与解析时，输出必须通过 Pydantic schema 校验。
6. 解析失败、schema 校验失败、关键字段缺失时，必须记录失败原因或质量状态，不得静默吞掉。
7. 解析结果写入 `NormalizedJob` 中间结果或标准职位草稿，而不是直接作为最终推荐输入。
8. 推进 `RawJob.parse_status` 从 `pending` 到成功或失败终态，并与 `ISS-033` 审计链路兼容。

## 5. Out Of Scope

本 issue 不包含以下内容：

1. 不完成 `ISS-008` 的完整标准化、去重、入库和职位状态治理。
2. 不直接把解析结果送入推荐候选集或推荐排序。
3. 不扩展新的外部依赖包，除非仓库现有能力无法满足且后续获得明确批准。
4. 不建设完整运营页面，只需为后续排查保留可读状态、错误信息和审计摘要。
5. 不在首期承诺高复杂度行业/岗位 taxonomy 体系，只需提供首批可用岗位类别抽取边界。

## 6. 依赖与前置条件

1. `ISS-006` 已提供 `RawJob` 存储与 `parse_status` 状态基础，JD 解析必须直接消费这条边界，而不是重复建立原始职位输入模型。
2. `ISS-033` 已定义 `task_runs`、`task_events`、`ai_call_logs` 等审计底座，JD 解析需要复用其状态和日志模型。
3. `backend/app/models/jobs.py` 已存在 `Job` 标准职位字段与 `quality_status`，说明首期解析结果应面向既有字段集合设计，避免重新发明另一套目标结构。
4. `backend/app/jobs/cleaning.py` 已实现最小清洗规则，并明确 `INCOMPLETE`、`EXPIRED` 等质量边界，本 issue 需要与这些后续规则对齐，而不是绕开它们。

## 7. 验收标准拆解

基于 issue 原始验收标准，首期应至少满足：

1. 输入一条 `RawJob` 后，可以得到一份结构化解析结果对象。
2. 当职位名称、公司名称、地点或描述缺失时，结果被明确标记为信息不完整，而不是伪装成正常职位。
3. 当 AI 输出格式不合法、schema 校验失败或模型调用失败时，系统有失败记录，并可从状态或日志看出失败原因。
4. 解析结果进入中间态或草稿态，后续仍需经过清洗和状态处理，不能直接进入推荐链路。

## 8. 风险与开放问题

1. 当前仓库已有 `Job` 主表，但未见显式 `NormalizedJob` 模型；技术设计需要明确首期是新增中间表、扩展草稿态，还是先以结构化草稿对象落库。
2. `RawJob.parse_status` 当前只明显支持 `pending` 基线，技术设计需要明确成功/失败状态与错误摘要字段的最小闭环。
3. `OpenAI Responses API` 的输出结构、模型选择、重试和超时策略需要与 `ISS-033` 的 `ai_call_logs` 对齐，避免后续每个 AI 能力重复造轮子。
4. 规则解析与 AI 解析的职责划分需要谨慎设计。若规则层过弱，会把所有解析压力推给 AI；若规则层过重，则容易演变成难维护的专用解析器。
5. `Job.quality_status` 目前由清洗逻辑维护，本 issue 需要避免把“解析阶段质量”与“入库后职位质量”混成一个状态层。

## 9. 推荐下一步

建议进入 Step 2 技术设计，并重点回答以下问题：

1. `NormalizedJob` 中间结果的落地点是什么，如何与现有 `Job` 模型和后续 `ISS-008` 衔接。
2. JD 解析任务的输入输出 schema、状态流转、失败记录和审计链路如何定义。
3. 规则解析、AI 解析、Pydantic 校验、持久化之间的顺序、降级和重试策略如何设计。
4. 哪些关键字段决定“信息不完整”，哪些字段只影响置信度或低优先级质量提示。
