# ISS-007 Implementation Plan：实现 JD 解析与标准字段抽取

## 1. Issue 信息

- Issue ID：`ISS-007`
- 标题：实现 JD 解析与标准字段抽取
- 依赖：`ISS-006`、`ISS-033`
- 计划依据：
  - `docs/issue-workflow/01-issue-briefs/ISS-007-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-007-technical-design.md`

## 2. 实施目标

在不扩大到运营端手动补跑 API、`ISS-008` 清洗入库逻辑或推荐链路消费改造的前提下，先完成一个最小可用的 JD 解析中间层。该中间层要能接收单条 `RawJob`，运行规则解析 + AI 解析 + Pydantic 校验，生成 `NormalizedJob`，并把解析状态、字段完整度和失败记录落到现有状态与审计体系中。

## 3. 可能改动的文件 / 模块

### 3.1 模型与枚举

1. `backend/app/models/enums.py`
2. `backend/app/models/jobs.py`
3. `backend/app/models/__init__.py`

### 3.2 解析服务

1. `backend/app/jobs/__init__.py`
2. `backend/app/jobs/parsers.py`
3. `backend/app/jobs/cleaning.py`
4. 新增 `backend/app/jobs/jd_parsing.py`
5. 新增 `backend/app/jobs/jd_schema.py`

### 3.3 任务与审计复用

1. `backend/app/tasks/service.py`
2. `backend/app/core/observability.py`

### 3.4 数据迁移

1. 新增 `backend/migrations/versions/0003_add_normalized_jobs_schema.py`

### 3.5 测试

1. 新增 `backend/tests/test_jd_parsing_rules.py`
2. 新增 `backend/tests/test_jd_parsing_service.py`
3. 新增 `backend/tests/test_normalized_job_models.py`
4. 更新 `backend/tests/test_models_metadata.py`
5. 更新 `backend/tests/test_migrations.py`
6. 如有必要，更新 `backend/tests/fixtures/loader.py`

## 4. 构建顺序

## 4.1 第一阶段：先落模型与迁移骨架

目标是先把 `NormalizedJob` 中间结果容器和解析阶段质量枚举建立起来，再接服务逻辑。

执行项：

1. 在 `enums.py` 增加 `NormalizedJobParseQualityStatus`。
2. 在 `jobs.py` 增加 `NormalizedJob` 模型、与 `RawJob` 的关联关系、必要索引与唯一约束。
3. 增加 Alembic migration，创建 `normalized_jobs` 表。
4. 补 metadata / migration 测试，先把 schema 锁住。

原因：

1. 服务层最终要持久化 `NormalizedJob`，没有表结构就无法完整设计状态闭环。
2. 先锁 schema 可以降低后续服务逻辑改来改去带来的迁移返工。

## 4.2 第二阶段：实现纯规则与 schema 层

目标是先完成不依赖真实 AI 的部分，让单元测试先锁住关键输入输出边界。

执行项：

1. 在 `jd_schema.py` 定义 Pydantic 输出 schema。
2. 在 `jd_parsing.py` 中实现：
   - `build_raw_job_parse_input()`
   - `extract_rule_based_fields()`
   - `derive_parse_quality()`
3. 为规则层补单元测试，覆盖基础字段预填、缺字段判定和低置信度逻辑。

原因：

1. 规则层和质量判定是可确定逻辑，适合先锁定。
2. 先建立 deterministic 层，可以让 AI 集成只承担补全而不是承担全部逻辑。

## 4.3 第三阶段：接入 AI 调用与任务审计

目标是把 `jd_parse` 任务闭环搭起来，但首期通过可替换的 AI 调用边界和 mock 测试完成，不依赖真实联网调用。

执行项：

1. 在 `jd_parsing.py` 中增加：
   - `call_jd_parse_ai()`
   - `validate_parsed_job_payload()`
   - `parse_raw_job()`
2. 复用 `tasks/service.py` 的：
   - `create_task_run()`
   - `append_task_event()`
   - `mark_task_running()`
   - `mark_task_succeeded()`
   - `mark_task_failed()`
   - `log_ai_call_started()`
   - `log_ai_call_succeeded()`
   - `log_ai_call_failed()`
3. 把 `task_type=jd_parse`、`capability_name=jd_parse` 固化到解析服务。
4. 在解析成功时 upsert `NormalizedJob` 并更新 `RawJob.parse_status=parsed`。
5. 在解析失败时更新 `RawJob.parse_status=failed` 并留下失败摘要。

原因：

1. 技术设计已经明确现有 observability 能直接复用。
2. 先走 service 层，比先建 API 更收敛范围，也更符合当前验收要求。

## 4.4 第四阶段：补齐集成测试与回归

目标是用 fixture 和 mock AI 返回把验收标准锁实。

执行项：

1. 为完整 `RawJob` 样例测试成功解析路径。
2. 为缺少关键信息的 `RawJob` 测试 `incomplete` 路径。
3. 为 AI 返回坏格式 payload 的场景测试失败路径。
4. 确认成功解析后不会写 `Job`，只写 `NormalizedJob`。
5. 确认 `RawJob.parse_status`、`task_run`、`task_event`、`ai_call_log` 状态一致。

## 5. 数据迁移顺序

## 5.1 迁移内容

新 migration 需要包含：

1. `normalized_jobs` 表
2. `raw_job_id` 唯一约束
3. `parse_quality_status` 索引
4. 与 `raw_jobs.id` 的外键

## 5.2 迁移顺序

顺序：

1. 先在 ORM 模型中新增枚举与模型
2. 再生成 / 编写 `0003_add_normalized_jobs_schema.py`
3. 最后补 migration 测试和 metadata 测试

注意：

1. 不修改 `0001`、`0002` 已存在 migration
2. 不在本 issue 中改动 `raw_jobs` 既有列结构，除非实现时发现不可避免的小范围补充

## 6. 服务实现顺序

## 6.1 `jd_schema.py`

先定义：

1. AI 输出 schema
2. 字段约束
3. salary / deadline / apply_method 的校验规则

## 6.2 `jd_parsing.py`

实现顺序建议：

1. 输入装配函数
2. 规则预提取函数
3. 质量派生函数
4. `NormalizedJob` upsert helper
5. AI 调用封装
6. 总入口 `parse_raw_job()`

## 6.3 模块边界

边界要求：

1. `jd_schema.py` 只放 schema 和校验，不写数据库逻辑。
2. `jd_parsing.py` 负责编排解析流程与状态流转。
3. `cleaning.py` 仍只负责 `ISS-008` 前置的最小清洗，不把 JD 解析逻辑塞回去。

## 7. 测试实现顺序

## 7.1 先补模型 / 迁移测试

先锁：

1. 表是否存在
2. 约束是否存在
3. 关系是否存在

## 7.2 再补规则层测试

锁定：

1. `raw_title` / `raw_company` / `raw_location` 的预填行为
2. `raw_description + raw_requirements + snapshot_text` 的组装规则
3. 缺关键字段时的 `missing_fields`
4. 低置信度阈值映射

## 7.3 最后补解析服务测试

锁定：

1. 成功路径
2. schema 校验失败路径
3. provider 失败路径
4. `RawJob.parse_status` 更新
5. `task_run` / `task_event` / `ai_call_log` 写入
6. 不写入 `Job`

## 8. 手动验证路径

代码完成后，手动验证顺序建议如下：

1. 运行模型与迁移测试，确认 `normalized_jobs` schema 正常。
2. 运行 JD 解析单元测试，确认规则层、质量判定和失败分类正常。
3. 运行 JD 解析服务测试，确认状态流转和 observability 记录完整。
4. 如项目已有统一测试入口，再补跑相关 jobs / observability 回归测试。

## 9. 风险与约束

1. 当前仓库尚未看到现成的 OpenAI Responses API 调用封装，首期实现要先用可 mock 的 service 边界，不要把 provider 细节散落进业务逻辑。
2. `backend/app/jobs/parsers.py` 已服务于抓取 HTML 解析，JD 结构化解析最好独立放到 `jd_parsing.py`，避免职责混杂。
3. `RawJob.parse_status=parsed` 只表示结构化结果合法，不表示清洗完成或可推荐，测试中要明确锁住这个语义。
4. `NormalizedJob` 首期只保留当前版本，不做版本历史；实现时不要顺手扩成版本化系统。

## 10. 不在本计划内的内容

以下内容即使技术上顺手，也不纳入本次实现：

1. 运营端手动触发 JD 解析 API
2. `ISS-008` 的清洗入库和 `Job` 写入
3. 推荐链路消费 `NormalizedJob`
4. 批量解析任务编排
5. 真实联网 OpenAI 集成验证
