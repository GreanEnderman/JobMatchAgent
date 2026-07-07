# ISS-011 Technical Design：实现职位状态维护

## 1. Issue 信息

- Issue ID：`ISS-011`
- 标题：实现职位状态维护
- 依赖：`ISS-008`、`ISS-033`
- 已批准范围来源：
  - `docs/issue-workflow/01-issue-briefs/ISS-011-brief.md`
  - `docs/base/Issues.md`
  - `docs/base/ModuleRequirements.md`
  - `backend/app/models/enums.py`
  - `backend/app/models/jobs.py`
  - `backend/app/recommendations/candidates.py`
  - `backend/app/tasks/service.py`

## 2. 已批准范围摘要

本 issue 的目标是在现有 `Job` 主数据、推荐过滤和任务审计底座之上，补齐职位状态持续维护闭环，使系统能够：

1. 基于 `deadline` 自动把职位推进到 `closing_soon` 或 `closed`。
2. 在来源失效或持续异常时，把职位标记为 `abnormal`。
3. 支持运营手动上架 / 下架，并让该人工决策立即影响推荐与展示。
4. 让学生列表与推荐候选集合对不可投递职位执行一致过滤。
5. 复用 `ISS-033` 的任务与审计模型记录自动扫描和人工状态变更。

本期不做完整运营后台页面，不重做抓取、标准化、提醒发送编排或复杂来源健康评分体系。

## 3. 设计决策摘要

本设计做以下核心决策：

1. **职位状态维护拆成“自动状态”和“人工覆盖”两层**，避免手动下架被定时任务覆盖。
2. **保留 `Job.status` 作为外部消费主字段**，但新增最小状态治理元数据字段，用于区分自动计算结果与人工覆盖结果。
3. **定时任务只负责计算自动状态，不直接抹掉人工 `offline`**。
4. **`closing_soon` 定义为“截止时间距离当前不超过 72 小时且未过期”**，首期固定为服务常量，不做配置中心。
5. **来源异常以 `JobSource.status=failed/inactive` 为主信号**，结合 source mapping 是否仍有任何 active source，判定 `Job` 是否进入 `abnormal`。
6. **学生展示与推荐消费统一依赖 `Job.status`**，把 `closed`、`offline`、`abnormal` 排除在外，避免每条链路自己推断。
7. **自动扫描任务与人工上下架都必须接入 `ISS-033` 审计链路**，确保状态来源可回溯。

这样做的原因是：

1. 当前 `recommendations/candidates.py` 已直接消费 `Job.status`，继续以它作为统一出口改动最小。
2. 单靠 `Job.status` 一个字段无法表达“这个状态是自动规则算的，还是人工锁定的”，需要补最小治理字段。
3. 当前仓库已有 `TaskRun`、`TaskEvent`、`ReviewAuditLog` 服务入口，适合直接复用，不需要重复造任务审计模型。

## 4. 受影响模块

### 4.1 后端模块

- `backend/app/models/enums.py`
- `backend/app/models/jobs.py`
- `backend/app/jobs/router.py`
- 新增 `backend/app/jobs/status_maintenance.py`
- 新增 `backend/app/jobs/job_status_queries.py` 或等价查询封装
- `backend/app/recommendations/candidates.py`
- `backend/app/tasks/service.py`
- `backend/tests/`

### 4.2 数据与迁移

- 新增 Alembic migration，补充职位状态治理字段与必要索引

### 4.3 后续消费模块

- 学生职位列表查询链路
- 即将截止提醒模块
- 运营审核 / 上下架链路

## 5. 数据模型设计

## 5.1 继续使用 `Job.status` 作为对外主状态

本期不新建独立 `job_status_history` 主表，也不把状态判断下沉到运行时动态计算。继续以 `jobs.status` 作为：

1. 推荐候选过滤的统一判断字段
2. 学生列表展示过滤的统一判断字段
3. 提醒模块识别 `closing_soon` 的统一数据源

保留现有状态集合：

```text
recruiting
closing_soon
closed
offline
abnormal
pending_review
duplicate
```

其中本 issue 实际维护重点为：

```text
recruiting
closing_soon
closed
offline
abnormal
```

## 5.2 新增状态治理字段

为区分自动状态与人工覆盖，建议在 `Job` 上新增以下字段：

```text
status_manual_override BOOLEAN NOT NULL DEFAULT false
status_manual_reason TEXT NULL
status_manual_by_user_id UUID FK users.id NULL
status_manual_at TIMESTAMPTZ NULL
status_auto_candidate VARCHAR(40) NULL
status_auto_evaluated_at TIMESTAMPTZ NULL
status_source VARCHAR(40) NOT NULL DEFAULT 'system'
```

字段语义：

1. `status_manual_override`
   - 是否存在人工锁定状态。
2. `status_manual_reason`
   - 运营上下架原因或异常备注。
3. `status_manual_by_user_id`
   - 最后一次人工状态操作人。
4. `status_manual_at`
   - 最后一次人工状态操作时间。
5. `status_auto_candidate`
   - 自动任务本次计算出的状态候选值，例如 `recruiting`、`closing_soon`、`closed`、`abnormal`。
6. `status_auto_evaluated_at`
   - 最近一次自动状态评估时间。
7. `status_source`
   - 当前 `status` 来源，建议值：`system`、`manual`、`review`。

说明：

1. `status_auto_candidate` 允许自动任务持续写入，即便当前 `status` 被人工 `offline` 覆盖，也能保留自动判断结果，便于恢复时回落。
2. 不新建复杂状态机表，先以少量字段满足首期状态解释与防覆盖需求。

## 5.3 索引建议

建议新增索引：

```text
ix_jobs_status_manual_override(status_manual_override)
ix_jobs_status_auto_evaluated_at(status_auto_evaluated_at)
ix_jobs_status_source(status_source)
```

原因：

1. 便于扫描任务查询待评估记录。
2. 便于运营排查“哪些职位被人工锁定”。
3. 便于后续状态审计查询。

## 5.4 不修改 `JobQualityStatus`

本 issue 不引入新的 `quality_status` 值，也不让 `quality_status` 替代 `status`。

约束如下：

1. `status` 负责“职位当前是否可投递 / 可展示 / 可提醒”。
2. `quality_status` 继续负责“数据质量或来源质量标签”，如 `expired`、`source_abnormal`。
3. 自动状态任务在写 `Job.status` 时，可以同步把：
   - 过期职位写成 `quality_status=expired`
   - 来源异常职位写成 `quality_status=source_abnormal`
4. 但最终过滤仍以 `status` 为主，避免展示与推荐链路各自组合判断。

## 6. 状态机与优先级设计

## 6.1 自动状态候选计算规则

定义函数：

```text
compute_job_auto_status(job, now) -> JobStatus
```

计算顺序按优先级从高到低：

1. 若 `job.deadline` 存在且 `< now` -> `closed`
2. 若职位所有 active source 均失效或异常 -> `abnormal`
3. 若 `job.deadline` 存在且 `0 < deadline - now <= 72h` -> `closing_soon`
4. 否则 -> `recruiting`

说明：

1. `closed` 优先于 `abnormal`，因为用户最关心“已截止不可投递”。
2. `abnormal` 优先于 `closing_soon`，因为来源已失效时，即便快截止也不应当被当成正常提醒目标。
3. `closing_soon` 只针对仍可投递的正常职位。

## 6.2 人工覆盖优先级

人工状态优先级规则：

1. 若 `status_manual_override=true` 且当前 `status=offline`
   - 自动任务不得把 `status` 改回 `recruiting`、`closing_soon`、`closed`、`abnormal`
   - 但仍要更新 `status_auto_candidate`
2. 若人工执行“重新上架”
   - 清空人工覆盖标记
   - 将 `status` 回落到最新自动状态候选
3. 首期不支持人工把职位手动设为 `closed` 或 `abnormal`
   - 手动能力仅覆盖 `offline` / “恢复自动状态”

这样约束可以显著降低状态冲突复杂度。

## 6.3 `pending_review` 与 `duplicate` 的处理

本 issue 不主动改写以下状态：

1. `pending_review`
2. `duplicate`

规则：

1. 若职位当前为 `pending_review`
   - 自动状态任务只更新 `status_auto_candidate`
   - 不覆盖 `status`
2. 若职位当前为 `duplicate`
   - 自动状态任务跳过，不参与首期状态维护

原因：

1. 这两个状态分别属于审核流程与去重流程的主边界。
2. 本 issue 不应反向侵入 `ISS-010` / `ISS-031` 的领域决策。

## 7. 来源异常判定设计

## 7.1 来源异常最小规则

首期采用保守、可解释的最小判定：

职位进入 `abnormal` 的条件为：

1. 存在 `JobSourceMapping`
2. 该职位关联的所有 `JobSourceMapping.is_active=true` 的 source mapping 对应 `JobSource.status` 都不是 `active`
3. 且职位当前未截止、未人工下架、未审核挂起、未标记 duplicate

换言之：

1. 只要还有任一 active source 处于 `SourceStatus.ACTIVE`，职位就不因为来源健康度进入 `abnormal`
2. 当所有有效来源都失效/停用时，职位才进入 `abnormal`

## 7.2 为什么不用 `RawJob.fetch_status` 直接判定

首期不把单次抓取失败直接等价为职位异常，原因是：

1. `RawJob.fetch_status` 反映的是单次抓取记录，不足以表达来源当前整体可用性。
2. 单次失败可能是网络抖动，不应立即把职位下线。
3. 当前 `JobSource.status` 已是来源层摘要状态，更适合作为首期主信号。

后续若需要更细规则，可在新 issue 中引入：

1. 连续失败次数
2. 最近成功抓取时间
3. 按 source mapping 粒度异常而非整 job 异常

## 8. 异步任务设计

## 8.1 任务类型

建议新增任务类型：

```text
job_status_maintenance
```

触发源固定为：

```text
TaskTriggerSource.SCHEDULER
```

如后续支持运营手动补跑，可复用同一 task type，并把触发源设为 `manual`。

## 8.2 调度入口

建议在 `backend/app/jobs/status_maintenance.py` 提供：

```text
run_job_status_maintenance(session, *, now: datetime, limit: int | None = None) -> JobStatusMaintenanceResult
```

以及单条职位评估入口：

```text
refresh_job_status(session, *, job_id: UUID, now: datetime) -> Job
```

职责划分：

1. `refresh_job_status()`
   - 计算单条职位自动状态候选
   - 根据人工覆盖规则决定是否真正更新 `status`
   - 同步写 `quality_status` 衍生值
2. `run_job_status_maintenance()`
   - 扫描批量职位
   - 创建 `TaskRun`
   - 记录开始、批次、完成或失败事件
   - 返回统计摘要

## 8.3 扫描范围

首期扫描范围建议为：

1. `status` 属于 `recruiting`、`closing_soon`、`closed`、`abnormal`、`offline`、`pending_review`
2. 排除 `duplicate`
3. 若 `limit` 未传，则全量扫描

说明：

1. 即便 `closed` 也继续扫描，便于在数据恢复后保留一致自动候选记录
2. 即便 `offline` 也继续更新 `status_auto_candidate`，但不改人工状态

## 8.4 幂等与批处理

任务必须满足幂等：

1. 同一时刻对同一职位重复执行，不应产生不同业务结果
2. 若自动候选状态与现值一致，仅更新 `status_auto_evaluated_at`
3. 审计事件只记录一次任务级摘要，不为每条无变化记录单独写 `ReviewAuditLog`

批处理建议：

1. 每批 200-500 条职位
2. 每批 `flush()` 一次
3. 大批量运行时允许分批提交，避免长事务

## 8.5 任务审计

复用 `ISS-033`：

1. `create_task_run()`
   - `task_type=job_status_maintenance`
   - `related_entity_type=jobs`
   - `input_summary` 记录扫描范围、limit、manual_override_count 等
2. `append_task_event()`
   - `load_jobs`
   - `evaluate_auto_status`
   - `persist_status_updates`
3. `mark_task_succeeded()` / `mark_task_failed()`
   - 输出 `closed_count`、`closing_soon_count`、`abnormal_count`、`unchanged_count`、`manual_override_skipped_count`

## 9. 人工上下架设计

## 9.1 服务边界

建议新增两个服务函数：

```text
mark_job_offline(session, *, job_id: UUID, actor_user_id: UUID, reason: str | None) -> Job
restore_job_online(session, *, job_id: UUID, actor_user_id: UUID, reason: str | None, now: datetime) -> Job
```

行为：

### `mark_job_offline()`

1. 加载职位
2. 记录 `before_summary`
3. 写入：
   - `status=offline`
   - `status_manual_override=true`
   - `status_manual_reason=reason`
   - `status_manual_by_user_id=actor_user_id`
   - `status_manual_at=now`
   - `status_source=manual`
4. 写 `ReviewAuditLog(action_type=offline_job)`

### `restore_job_online()`

1. 加载职位
2. 重新计算 `status_auto_candidate`
3. 清除人工覆盖标记
4. 把 `status` 设为最新自动状态候选
5. 写 `ReviewAuditLog(action_type=restore_job_online)`

## 9.2 API 入口

首期继续放在 `backend/app/jobs/router.py` 的开发态运营入口：

```text
POST /dev/jobs/{job_id}/offline
POST /dev/jobs/{job_id}/restore
```

请求体建议：

```text
reason: str | None
actor_user_id: UUID
```

若当前仓库已有统一 operator 鉴权/上下文注入，再在实现阶段替换成真实登录用户，不在本 issue 预先扩展认证体系。

## 9.3 审计要求

每次人工状态变更都必须写 `ReviewAuditLog`：

1. `action_type=offline_job`
2. `action_type=restore_job_online`

`before_summary` / `after_summary` 至少包含：

```text
status
status_manual_override
status_source
status_auto_candidate
```

## 10. 列表与推荐过滤设计

## 10.1 推荐候选过滤

当前 `backend/app/recommendations/candidates.py` 已排除：

1. `closed`
2. `offline`
3. `abnormal`
4. `duplicate`
5. 若 `deadline < now` 也排除

本 issue 不需要重写推荐过滤规则，只需：

1. 保持该逻辑不回退
2. 补充测试覆盖 `offline` 与 `abnormal`
3. 明确 `closing_soon` 仍然允许进入推荐候选集合

## 10.2 学生列表展示过滤

学生可见列表统一规则建议为：

1. 仅展示 `recruiting`、`closing_soon`
2. 不展示 `closed`、`offline`、`abnormal`
3. `pending_review`、`duplicate` 也不进入学生视图

实现方式：

1. 若已有学生职位查询 service，直接在其 query 层过滤
2. 若当前尚未拆出正式查询 service，本期可新增 `job_status_queries.py`，封装：

```text
list_student_visible_jobs(...)
```

避免把过滤逻辑散落在多个 API 内。

## 11. 错误处理

建议新增错误分类：

```text
job_not_found
job_status_invalid_transition
job_status_restore_forbidden
job_status_maintenance_failed
job_manual_override_required
```

策略：

1. 职位不存在 -> 404
2. 对 `duplicate` 或非法对象执行人工恢复 -> 400
3. 批量任务失败 -> 标记 `TaskRunStatus.FAILED` 并保留 error summary
4. 单条职位评估失败不应吞掉异常；若是批量任务，可记录失败计数并继续处理剩余批次，具体在实现时二选一并保持一致

首期建议：**整批任务单条失败即 fail fast**，避免无感半成功。

## 12. 可观测性与审计

本 issue 要求以下证据链：

1. 自动任务有 `TaskRun`
2. 自动任务阶段有 `TaskEvent`
3. 人工上下架有 `ReviewAuditLog`
4. 职位本身保留：
   - `status_source`
   - `status_auto_candidate`
   - `status_auto_evaluated_at`
   - `status_manual_at`

这样可以回答：

1. 当前状态是谁写的
2. 自动任务最近一次算出了什么
3. 为什么职位还 offline
4. 一次状态扫描到底改了多少条职位

## 13. 测试计划

## 13.1 模型与迁移测试

新增或更新测试以锁定：

1. `Job` 新增状态治理字段存在
2. 必要索引存在
3. migration 可正常升级

## 13.2 单元测试

建议新增：

1. `test_refresh_job_status_marks_closed_when_deadline_passed`
2. `test_refresh_job_status_marks_closing_soon_within_72_hours`
3. `test_refresh_job_status_marks_abnormal_when_all_sources_inactive_or_failed`
4. `test_refresh_job_status_keeps_recruiting_when_any_source_active`
5. `test_manual_offline_blocks_automatic_status_override`
6. `test_restore_job_online_reverts_to_latest_auto_candidate`
7. `test_pending_review_status_is_not_overwritten_by_maintenance`
8. `test_duplicate_job_is_skipped_by_maintenance`

## 13.3 API 测试

建议新增：

1. `POST /dev/jobs/{job_id}/offline` 成功写入人工覆盖与审计
2. `POST /dev/jobs/{job_id}/restore` 成功恢复自动状态
3. 学生列表查询不返回 `offline`、`closed`、`abnormal`

## 13.4 推荐过滤测试

在现有 `test_recommendation_candidate_filter.py` 基础上补充：

1. `offline` 职位不进入 candidates
2. `abnormal` 职位不进入 candidates
3. `closing_soon` 职位仍可进入 candidates

## 13.5 任务审计测试

建议新增：

1. 执行状态维护任务后创建 `TaskRun`
2. 成功任务写入 `closed_count`、`closing_soon_count` 等摘要
3. 失败任务写入 `error_reason`

## 14. 实现清单

1. 在 `jobs` 表新增状态治理字段与索引
2. 新增 `status_maintenance.py`，实现单条与批量状态维护服务
3. 在 `router.py` 增加手动下架 / 恢复接口
4. 封装学生视图查询的状态过滤边界
5. 复用 `tasks/service.py` 记录自动任务和人工审计
6. 补齐模型、服务、API、推荐过滤测试

## 15. 剩余风险

1. `closing_soon=72h` 是首期产品常量，后续可能需要配置化。
2. 首期来源异常按 `JobSource.status` 做保守判定，仍可能无法覆盖“source active 但内容空白”这类细粒度异常。
3. 若未来支持更多人工状态类型，仅靠当前几列元数据可能不够，需要升级为状态变更历史表。
4. 当前学生列表真实消费链路如果在仓库中仍未完全显式化，实现阶段需要先确认入口，避免只覆盖 `/dev/jobs`。

