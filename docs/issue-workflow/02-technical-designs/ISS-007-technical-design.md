# ISS-007 Technical Design：实现 JD 解析与标准字段抽取

## 1. Issue 信息

- Issue ID：`ISS-007`
- 标题：实现 JD 解析与标准字段抽取
- 依赖：`ISS-006`、`ISS-033`
- 已批准范围来源：
  - `docs/issue-workflow/01-issue-briefs/ISS-007-brief.md`
  - `docs/base/Issues.md`
  - `docs/base/ModuleRequirements.md`
  - `backend/app/models/jobs.py`
  - `backend/app/models/observability.py`
  - `backend/app/jobs/cleaning.py`

## 2. 已批准范围摘要

本 issue 的目标是在 `RawJob` 与后续 `ISS-008` 清洗入库之间建立一个明确的 JD 解析层。该层接收单条 `RawJob`，通过规则解析 + `OpenAI Responses API` 提取结构化字段，使用 Pydantic schema 做强校验，把结果写入中间结果或标准职位草稿，并同步记录字段完整度、低置信度、解析失败和 AI 审计信息。

首期必须满足以下边界：

1. 解析结果不能直接进入推荐链路。
2. 关键字段缺失时必须显式标记信息不完整。
3. AI 输出格式非法时必须留下失败记录。
4. 解析任务要复用现有 `task_runs`、`task_events`、`ai_call_logs` 能力。

## 3. 设计决策摘要

本设计做以下核心决策：

1. **新增 `NormalizedJob` 中间结果表**，而不是把解析草稿直接写进 `Job`。
2. **保留 `RawJob.parse_status` 作为解析链路总状态**，只表达 `pending / parsed / failed`，不把字段质量直接塞进这个枚举。
3. **新增 `NormalizedJob.parse_quality_status` 与字段级元数据**，承载“信息不完整”“低置信度”“schema 校验失败后的可读摘要”等解析阶段质量语义。
4. **解析链路采用四段式顺序**：规则预提取 -> AI 补全 -> Pydantic 校验 -> 中间结果持久化。
5. **`ISS-008` 只消费 `NormalizedJob`**，不直接重新读 `RawJob` 做标准化主流程。

这样做的原因是：

1. `Job` 现有字段和 `quality_status` 已更偏向清洗后职位，不适合作为“解析中间态”容器。
2. 验收标准要求解析结果不能直接进推荐，而独立中间表最容易强制这一边界。
3. `RawJob.parse_status` 已经存在，适合做粗粒度状态；字段完整度、低置信度和草稿内容应落在新中间对象中。

## 4. 受影响模块

### 4.1 后端模块

- `backend/app/models/`
- `backend/app/jobs/`
- `backend/app/tasks/`
- `backend/migrations/`
- `backend/tests/`

### 4.2 后续消费模块

- `ISS-008` 的职位清洗与标准化链路
- `ISS-013` 的运营异常查看
- `ISS-033` 的任务状态与 AI 审计查询

## 5. 数据模型设计

## 5.1 新增 `NormalizedJob`

首期新增 `NormalizedJob` 中间结果表，职责是承接“已完成 schema 校验、但尚未完成最终清洗入库”的 JD 解析输出。

建议字段：

```text
id UUID PK
raw_job_id UUID FK raw_jobs.id UNIQUE NOT NULL
title VARCHAR(300) NULL
company_name VARCHAR(200) NULL
location_text VARCHAR(300) NULL
city VARCHAR(120) NULL
district VARCHAR(120) NULL
job_category VARCHAR(120) NULL
description TEXT NULL
requirements TEXT NULL
skills JSONB NOT NULL DEFAULT '[]'
education_requirement VARCHAR(120) NULL
major_requirement TEXT NULL
salary_min INTEGER NULL
salary_max INTEGER NULL
salary_text VARCHAR(200) NULL
deadline TIMESTAMPTZ NULL
apply_method JSONB NOT NULL DEFAULT '{}'
job_type VARCHAR(40) NULL
field_confidence JSONB NOT NULL DEFAULT '{}'
missing_fields JSONB NOT NULL DEFAULT '[]'
low_confidence_fields JSONB NOT NULL DEFAULT '[]'
parse_quality_status VARCHAR(40) NOT NULL
parser_version VARCHAR(80) NOT NULL
source_snapshot JSONB NOT NULL DEFAULT '{}'
schema_version VARCHAR(40) NOT NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

说明：

1. `raw_job_id` 唯一，保证一条 `RawJob` 首期只维护一份当前解析结果。
2. `description`、`requirements` 保留解析阶段文本，供 `ISS-008` 做后续清洗。
3. `field_confidence` 保存字段级置信度，例如：
   - `title: 0.96`
   - `company_name: 0.82`
   - `deadline: 0.40`
4. `missing_fields` 明确记录缺失关键字段。
5. `low_confidence_fields` 明确记录虽然有值但置信度过低的字段。
6. `parse_quality_status` 仅表示解析阶段质量，不与 `Job.quality_status` 混用。
7. `source_snapshot` 保存用于解析的脱敏输入摘要，例如 `raw_job_id`、`source_type`、原文字段长度、是否有 `snapshot_text`，不重复存整份 `raw_payload`。

## 5.2 新增 `NormalizedJobParseQualityStatus`

建议新增解析阶段质量枚举：

```text
normal
incomplete
low_confidence
failed
```

语义：

1. `normal`：关键字段齐全，且没有关键低置信度字段。
2. `incomplete`：缺少职位名称、公司名称、地点、描述中的一项或多项。
3. `low_confidence`：关键字段存在，但某些核心字段低于置信度阈值。
4. `failed`：本次解析流程未产出合法 `NormalizedJob` 记录，或只产出失败占位记录。

## 5.3 `RawJob` 保持的状态边界

`RawJob.parse_status` 继续使用现有枚举：

```text
pending
parsed
failed
```

状态规则：

1. 创建 `RawJob` 时默认 `pending`。
2. 解析成功并完成 `NormalizedJob` upsert 后，更新为 `parsed`。
3. AI 调用失败、schema 校验失败、持久化失败且未形成合法结果时，更新为 `failed`。
4. `parsed` 不等于“可推荐”，只表示“解析阶段有合法结构化结果”。

## 6. Pydantic Schema 设计

## 6.1 解析输出 schema

AI 最终输出必须匹配一个严格 schema，例如：

```text
ParsedJobSchema
- title: str | None
- company_name: str | None
- location_text: str | None
- city: str | None
- district: str | None
- job_category: str | None
- description: str | None
- requirements: str | None
- skills: list[str]
- education_requirement: str | None
- major_requirement: str | None
- salary_min: int | None
- salary_max: int | None
- salary_text: str | None
- deadline: datetime | None
- apply_method: dict[str, object]
- job_type: str | None
- field_confidence: dict[str, float]
```

校验约束：

1. `skills` 必须是字符串数组。
2. `field_confidence` 的 value 必须在 `0` 到 `1` 之间。
3. `salary_min <= salary_max`，若两者同时存在。
4. `deadline` 必须可被解析成合法时间。
5. `apply_method` 必须是对象，不能返回自由文本大段字符串。

## 6.2 持久化前派生规则

在 schema 校验通过后，由服务层派生：

1. `missing_fields`
2. `low_confidence_fields`
3. `parse_quality_status`
4. `parser_version`
5. `schema_version`

这样做可以避免把质量判定逻辑完全交给模型输出，保持系统判定口径稳定。

## 7. 解析流水线设计

## 7.1 触发方式

首期支持两类触发：

1. 内部函数 / service 直接调用：`parse_raw_job(raw_job_id=...)`
2. 后续任务队列调用：`jd_parse` task

首期即便没有完整 worker 编排，也要按 `ISS-033` 的任务模型组织流程，确保未来迁移到异步执行时不用重做状态边界。

## 7.2 执行顺序

建议执行顺序：

1. 加载 `RawJob`
2. 记录 `task_run`：`task_type=jd_parse`
3. 记录 `task_event(load_raw_job)`
4. 执行规则预提取
5. 记录 `task_event(rule_extract)`
6. 调用 `OpenAI Responses API`
7. 记录 `ai_call_logs`
8. 执行 Pydantic schema 校验
9. 记录 `task_event(validate_schema)`
10. 计算 `missing_fields` / `low_confidence_fields` / `parse_quality_status`
11. upsert `NormalizedJob`
12. 更新 `RawJob.parse_status`
13. 记录 `task_event(persist_normalized_job)`
14. 更新 `task_run` 为成功或失败

## 7.3 规则解析层职责

规则层只做高确定性提取和 prompt 约束增强，不承担完整业务判断。

建议规则层处理：

1. 预填 `title`：优先 `raw_title`
2. 预填 `company_name`：优先 `raw_company`
3. 预填 `location_text`：优先 `raw_location`
4. 组合解析文本：`raw_description + raw_requirements + snapshot_text`
5. 从 `raw_payload` 中抽取显式结构字段，例如已有 `deadline`
6. 对明显模板词做归一化，例如 `full time` / `fulltime`

不在规则层做：

1. 复杂行业 taxonomy 判断
2. 大规模技能语义归并
3. 过度依赖正则的长文本推断

## 7.4 AI 解析层职责

AI 层负责：

1. 从规则未完全覆盖的文本中补全字段。
2. 对岗位类别、技能要求、专业要求等半结构字段做抽取。
3. 输出字段级置信度。
4. 在已有规则预提取结果的前提下进行补强，而不是从零自由生成。

Prompt 策略要求：

1. 明确声明输出必须符合 JSON schema。
2. 规则层已提取出的高确定性字段应作为参考输入，要求 AI 优先保守复用。
3. 无法确认时返回 `null`，而不是编造内容。
4. 不要求模型输出 `parse_quality_status`，由系统自行判定。

## 8. 质量状态与判定规则

## 8.1 关键字段

以下字段定义为首期关键字段：

1. `title`
2. `company_name`
3. `location_text` 或 `city`
4. `description`

任一缺失时：

1. `NormalizedJob.parse_quality_status = incomplete`
2. 对应字段加入 `missing_fields`
3. 即便 `RawJob.parse_status = parsed`，也不能直接进入推荐链路

## 8.2 低置信度阈值

建议阈值：

1. 关键字段低于 `0.70` 记为低置信度
2. 非关键字段低于 `0.50` 记为低置信度

判定：

1. 若关键字段齐全但存在关键低置信度项，`parse_quality_status = low_confidence`
2. 若关键字段缺失，始终优先标记 `incomplete`
3. 只有关键字段齐全且无关键低置信度项时，才标记 `normal`

## 8.3 与 `Job.quality_status` 的关系

关系约束：

1. `NormalizedJob.parse_quality_status` 仅用于解析阶段。
2. `Job.quality_status` 仅由 `ISS-008` 清洗与入库阶段最终决定。
3. `ISS-008` 消费 `NormalizedJob` 时可把 `incomplete` 映射成 `JobQualityStatus.INCOMPLETE`，但映射发生在清洗阶段，不在本 issue 内提前写 `Job`。

## 9. 错误处理与审计设计

## 9.1 失败分类

建议使用以下错误分类摘要：

```text
raw_job_not_found
input_missing_description
provider_error
timeout
schema_validation_error
persistence_error
unexpected_error
```

## 9.2 `task_runs` 设计

`TaskRun.task_type` 固定为：

```text
jd_parse
```

建议 `input_summary` 包含：

```text
raw_job_id
source_id
source_type
has_raw_title
has_raw_company
has_raw_location
has_raw_description
description_chars
snapshot_text_chars
```

建议 `output_summary` 包含：

```text
normalized_job_id
parse_status
parse_quality_status
missing_fields_count
low_confidence_fields_count
parsed_fields_count
```

## 9.3 `task_events` 设计

建议事件序列：

1. `load_raw_job`
2. `rule_extract`
3. `call_ai`
4. `validate_schema`
5. `persist_normalized_job`

每个事件记录：

1. `stage`
2. `status`
3. `duration_ms`
4. `input_summary` / `output_summary`
5. `error_reason`

## 9.4 `ai_call_logs` 设计

`AiCallLog.capability_name` 固定为：

```text
jd_parse
```

建议 `input_summary` 仅保留：

1. `raw_job_id`
2. `source_type`
3. `description_chars`
4. `requirements_chars`
5. `snapshot_text_chars`
6. `pre_filled_fields`

建议 `prompt_summary` 仅保留：

1. prompt 模板名
2. parser version
3. schema version
4. 输入长度摘要

建议 `output_summary` 保留：

1. `parsed_fields_count`
2. `null_fields_count`
3. `missing_fields_count`
4. `low_confidence_fields_count`

不得记录：

1. 完整 JD 长文本
2. 完整 prompt
3. 整段模型原始文本响应

## 10. 持久化策略

## 10.1 upsert 规则

对 `NormalizedJob` 使用 `raw_job_id` 维度 upsert：

1. 首次解析创建新记录。
2. 再次解析覆盖当前中间结果。
3. 每次覆盖更新 `parser_version`、`schema_version`、`field_confidence`、质量摘要。

## 10.2 重试语义

重试时：

1. 原有失败 `task_run` 保留，不覆盖历史。
2. 新建新的 `task_run` 和 `ai_call_log`。
3. `NormalizedJob` 只保留当前最新版本内容。
4. 若重试成功，`RawJob.parse_status` 从 `failed` 更新为 `parsed`。

## 11. API 与服务边界

## 11.1 服务函数建议

建议新增服务接口：

```text
parse_raw_job(raw_job_id: UUID, *, request_id: str | None = None, correlation_id: str | None = None) -> NormalizedJob
```

内部拆分：

```text
build_raw_job_parse_input()
extract_rule_based_fields()
call_jd_parse_ai()
validate_parsed_job_payload()
derive_parse_quality()
upsert_normalized_job()
```

## 11.2 首期是否暴露 API

首期不强制新增对外 API。

原因：

1. issue 验收要求是“输入一条 `RawJob` 能输出解析结果”，不要求运营端立即手动触发接口。
2. 先落 service + tests 更利于保持范围收敛。
3. 若后续需要运营补跑，可在 `ISS-013` 或专门 dev/operator 路由中补最小触发入口。

## 12. 测试计划

## 12.1 单元测试

建议新增：

```text
backend/tests/test_jd_parsing_rules.py
backend/tests/test_jd_parsing_service.py
backend/tests/test_normalized_job_models.py
```

覆盖：

1. 规则层能从 `RawJob` 抽出基础字段。
2. AI 返回合法 payload 时可通过 Pydantic 校验。
3. AI 返回非法 payload 时标记失败并写审计摘要。
4. 缺少 `title` / `company_name` / `location` / `description` 时标记 `incomplete`。
5. 低置信度字段会进入 `low_confidence_fields`。
6. 成功解析后 `RawJob.parse_status = parsed`。
7. 失败解析后 `RawJob.parse_status = failed`。

## 12.2 模型与迁移测试

建议覆盖：

1. `normalized_jobs` 表存在。
2. `raw_job_id` 唯一约束存在。
3. 与 `raw_jobs` 的外键存在。
4. `parse_quality_status` 索引存在。

## 12.3 集成验证

使用 fixture 验证：

1. 给一条完整 `RawJob`，可得到 `NormalizedJob`。
2. 给一条缺少公司或地点的 `RawJob`，结果为 `incomplete`。
3. 给一条 AI 输出坏格式的模拟响应，系统留下失败 `task_run` 与 `ai_call_log`。

## 13. 实施清单

1. 在 `backend/app/models/` 新增 `NormalizedJob` 模型及解析质量枚举。
2. 新增 Alembic migration。
3. 在 `backend/app/jobs/` 新增 JD 解析 schema、规则层和服务层。
4. 复用 `backend/app/tasks/service.py` 的任务状态与 AI 日志 helper。
5. 补测试，锁定状态流转、失败记录和质量判定。
6. 确保解析结果不写入 `Job`，只写 `NormalizedJob`。

## 14. 剩余风险

1. 首期岗位类别与技能抽取仍会受 prompt 质量影响，需要后续样本迭代。
2. 如果 `RawJob` 原始文本质量很差，AI 也只能输出 `incomplete` 或低置信度结果，这属于预期而不是异常。
3. `NormalizedJob` 采用“单条当前版本”而非历史版本表，适合 MVP，但后续若需要完整解析版本追溯，可能要补版本化表或审计快照。
4. 若未来要批量解析，需要再补批处理入口和并发控制，但不在本 issue 范围内。
