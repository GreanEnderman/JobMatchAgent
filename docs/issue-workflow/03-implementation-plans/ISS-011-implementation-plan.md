# ISS-011 Implementation Plan：实现职位状态维护

## 1. Issue 信息

- Issue ID：`ISS-011`
- 标题：实现职位状态维护
- 设计输入：
  - `docs/issue-workflow/01-issue-briefs/ISS-011-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-011-technical-design.md`

## 2. 计划目标

在不重做现有职位标准化、抓取和推荐主链路的前提下，为 `Job` 主数据补齐一个最小可用、可审计、可测试的状态维护闭环，完成以下能力：

1. 基于 `deadline` 自动把职位推进到 `closing_soon` 或 `closed`
2. 基于来源健康度把职位推进到 `abnormal`
3. 支持运营手动下架与恢复自动状态
4. 保证 `closed`、`offline`、`abnormal` 职位不进入学生列表与推荐候选集合
5. 用 `TaskRun` / `TaskEvent` / `ReviewAuditLog` 记录自动维护任务与人工状态变更

## 3. 可能变更文件 / 模块

### 3.1 数据模型与导出

- `backend/app/models/jobs.py`
- `backend/app/models/__init__.py`

### 3.2 迁移

- 新增 `backend/migrations/versions/0006_add_job_status_maintenance_fields.py`
- `backend/tests/test_migrations.py`

### 3.3 状态维护服务

- 新增 `backend/app/jobs/status_maintenance.py`
- 可能新增 `backend/app/jobs/job_status_queries.py`

### 3.4 API / 查询层

- `backend/app/jobs/router.py`
- `backend/app/jobs/job_queries.py`

### 3.5 推荐与消费过滤

- `backend/app/recommendations/candidates.py`

### 3.6 测试

- `backend/tests/test_models_metadata.py`
- 新增 `backend/tests/test_job_status_maintenance_service.py`
- 新增 `backend/tests/test_job_status_maintenance_api.py`
- `backend/tests/test_recommendation_candidate_filter.py`
- `backend/tests/test_job_api.py`

必要时可补：

- `backend/tests/fixtures/datasets/jobs.json`
- `backend/tests/fixtures/datasets/raw_jobs.json`
- `backend/tests/fixtures/loader.py`

## 4. 构建顺序

按以下顺序实施，降低状态边界漂移风险：

1. 先做 migration 与 SQLAlchemy model
2. 再做状态维护 service 与单条状态计算逻辑
3. 再接入批量任务审计
4. 再实现人工下架 / 恢复 API
5. 再统一学生列表与推荐过滤边界
6. 最后补齐模型、服务、API、回归测试

## 5. 数据迁移实施顺序

## 5.1 新增字段与索引

在 `0006_add_job_status_maintenance_fields.py` 中补充：

1. `jobs.status_manual_override`
2. `jobs.status_manual_reason`
3. `jobs.status_manual_by_user_id`
4. `jobs.status_manual_at`
5. `jobs.status_auto_candidate`
6. `jobs.status_auto_evaluated_at`
7. `jobs.status_source`

同时新增索引：

1. `ix_jobs_status_manual_override`
2. `ix_jobs_status_auto_evaluated_at`
3. `ix_jobs_status_source`

## 5.2 历史数据初始化

迁移阶段只做最小安全回填：

1. `status_manual_override=false`
2. `status_source='system'`
3. `status_auto_candidate` 初始回填为当前 `jobs.status`
4. `status_auto_evaluated_at` 可为空，不强制回填历史时间

这样可以保证：

1. 历史数据升级后立即可读
2. 不在 migration 里引入复杂业务重算
3. 真正状态纠偏由后续维护任务负责

## 5.3 不在 migration 中做的事

以下逻辑不放在迁移里：

1. 按 `deadline` 批量重算 `closed`
2. 按 source mapping 批量重算 `abnormal`
3. 历史人工上下架审计推断

原因：

1. 这些都依赖业务规则与运行时 service
2. migration 应保持轻量、可回滚、低副作用

## 6. 模型实施顺序

## 6.1 `jobs.py`

在 `Job` 上新增字段，并补充关系：

1. `status_manual_by_user_id -> users.id`
2. 如需要，可加 `status_manual_by_user: relationship("User")`

实现要求：

1. 字段命名和当前 `jobs.py` 风格保持一致
2. `status_auto_candidate` 先用 `String(40)`，不新建数据库 enum
3. 避免改动现有 `status` / `quality_status` 字段定义，减少影响面

## 6.2 `models/__init__.py`

若新增了新的关系导出需求，补齐 `Job` 相关导出，保证：

1. 元数据测试能识别新增字段
2. 其他模块可从 `app.models` 正常导入

## 7. 状态维护服务实施顺序

## 7.1 新增 `status_maintenance.py`

建议按以下顺序实现：

1. 状态维护错误类型 `JobStatusMaintenanceError`
2. 常量：
   - `CLOSING_SOON_HOURS = 72`
3. 辅助函数：
   - `_has_any_active_source(job)`
   - `_compute_auto_status(job, now)`
   - `_apply_quality_status_from_state(job, auto_status)`
4. 单条刷新函数：
   - `refresh_job_status(...)`
5. 批量维护任务：
   - `run_job_status_maintenance(...)`
6. 人工动作函数：
   - `mark_job_offline(...)`
   - `restore_job_online(...)`

## 7.2 单条状态刷新

`refresh_job_status()` 的实现顺序建议为：

1. 加载 `Job`
2. 处理跳过逻辑：
   - `duplicate`
   - `pending_review`
3. 计算 `auto_status`
4. 更新：
   - `status_auto_candidate`
   - `status_auto_evaluated_at`
5. 若 `status_manual_override=true` 且 `status=offline`
   - 不覆盖 `status`
   - 直接返回
6. 否则写入：
   - `status=auto_status`
   - `status_source='system'`
7. 根据自动状态同步 `quality_status`
8. `flush()`

## 7.3 来源异常判定

实现时按保守顺序判断：

1. 若无 `source_mappings`
   - 不主动判 `abnormal`
2. 过滤 `is_active=true` 的 mapping
3. 若 active mappings 为空
   - 不主动判 `abnormal`
4. 只要其中任一 mapping 对应 `JobSource.status == active`
   - 不进入 `abnormal`
5. 所有 active mappings 对应 source 都非 active
   - 进入 `abnormal`

这样可以避免把数据不全职位误杀为异常。

## 7.4 手动上下架

### `mark_job_offline()`

实现顺序：

1. 读取当前职位
2. 记录 `before_summary`
3. 写人工覆盖字段
4. 写 `status=offline`
5. 写 `status_source='manual'`
6. 写 `ReviewAuditLog`
7. `flush()`

### `restore_job_online()`

实现顺序：

1. 读取当前职位
2. 先计算最新 `auto_status`
3. 清理人工覆盖字段
4. 将 `status` 设为最新 `auto_status`
5. 写 `status_source='system'`
6. 写 `ReviewAuditLog`
7. `flush()`

## 8. 异步任务与审计接入顺序

## 8.1 批量任务接入 `tasks/service.py`

`run_job_status_maintenance()` 复用：

1. `create_task_run()`
2. `mark_task_running()`
3. `append_task_event()`
4. `mark_task_succeeded()`
5. `mark_task_failed()`

建议事件顺序：

1. `load_jobs`
2. `evaluate_auto_status`
3. `persist_status_updates`

## 8.2 输出摘要

成功任务输出至少包含：

1. `scanned_count`
2. `closed_count`
3. `closing_soon_count`
4. `abnormal_count`
5. `recruiting_count`
6. `manual_override_skipped_count`
7. `unchanged_count`

失败任务输出至少包含：

1. `failed_stage`
2. `failed_job_id` 如适用
3. `scanned_before_failure`

## 8.3 执行策略

首期建议实现为同步 service，可被未来 scheduler 或 dev endpoint 调用：

1. 先不强依赖真实 worker
2. 先把任务状态和业务逻辑稳定下来
3. 后续再由外层调度器封装成定时作业

## 9. API 与查询层实施顺序

## 9.1 `router.py`

在现有 `/dev/jobs/*` 风格下新增：

1. `JobStatusUpdateRequest`
2. 如需要，`JobStatusMaintenanceRunRequest`

建议新增接口顺序：

1. `POST /dev/jobs/{job_id}/offline`
2. `POST /dev/jobs/{job_id}/restore`
3. 可选：`POST /dev/jobs/status-maintenance/run`

其中第 3 个接口只作为 dev/manual 补跑入口，若实现期发现会扩大范围，可暂缓。

## 9.2 `job_queries.py`

先补统一过滤封装，再接 API：

1. 新增或扩展学生可见查询：
   - `list_student_visible_jobs(...)`
2. 过滤规则固定为：
   - 仅 `recruiting`
   - 仅 `closing_soon`
3. 不把该规则散落到路由层手写 SQLAlchemy 条件

## 9.3 `job_api.py` 兼容

如果当前 `GET /dev/jobs` 仍是通用调试入口：

1. 不强制修改其默认行为为“学生视图”
2. 学生视图过滤应放在新 query/service 中
3. 若当前已有学生面向 API，再在那里接入统一过滤

这样能避免把调试接口和用户消费接口混为一谈。

## 10. 推荐与展示消费顺序

## 10.1 推荐过滤

`recommendations/candidates.py` 当前已排除：

1. `closed`
2. `offline`
3. `abnormal`
4. `duplicate`
5. `deadline < now`

本期只做两件事：

1. 锁定当前行为不回退
2. 补充测试覆盖 `offline`、`abnormal`、`closing_soon`

## 10.2 学生列表展示

如果仓库已有正式学生列表查询：

1. 优先改正式 query/service
2. 不把 `/dev/jobs` 当作唯一学生展示入口

如果尚未显式存在：

1. 先新增 `list_student_visible_jobs()`
2. 在测试中锁定状态过滤语义
3. 后续由真正学生 API 复用

## 11. 测试实施顺序

## 11.1 元数据与迁移测试

先改：

1. `backend/tests/test_models_metadata.py`
2. `backend/tests/test_migrations.py`

新增断言：

1. `jobs` 表新增字段存在
2. 新索引存在
3. `0006_add_job_status_maintenance_fields.py` 存在

## 11.2 服务测试

新增 `backend/tests/test_job_status_maintenance_service.py`，优先覆盖：

1. 截止时间已过 -> `closed`
2. 72 小时内 -> `closing_soon`
3. 至少一个 source active -> `recruiting`
4. 所有 active source failed/inactive -> `abnormal`
5. 手动 `offline` 后自动任务不覆盖
6. 恢复上线后回落到 `status_auto_candidate`
7. `pending_review` 不被覆盖
8. `duplicate` 被跳过

## 11.3 API 测试

新增 `backend/tests/test_job_status_maintenance_api.py`，覆盖：

1. `/dev/jobs/{job_id}/offline` 成功写入
2. `/dev/jobs/{job_id}/restore` 成功恢复
3. 审计日志被写入
4. 非法 job 返回 `job_not_found`

## 11.4 推荐回归

更新 `backend/tests/test_recommendation_candidate_filter.py`：

1. `offline` 职位不进入 candidates
2. `abnormal` 职位不进入 candidates
3. `closing_soon` 职位仍可进入 candidates

## 11.5 列表 / 查询回归

更新 `backend/tests/test_job_api.py` 或对应 query 测试：

1. 学生可见查询只返回 `recruiting`、`closing_soon`
2. `closed`、`offline`、`abnormal` 不出现在学生结果中

## 12. 手工验证路径

实现完成后按以下顺序验证：

1. 跑 migration / metadata 测试，确认 schema 就位
2. 跑 service 测试，确认自动状态计算与人工覆盖逻辑正确
3. 跑 API 测试，确认人工下架 / 恢复与审计正常
4. 跑推荐过滤测试，确认不可投递职位不进候选集合
5. 如有学生列表查询测试，再验证展示过滤

建议最少执行：

1. `pytest backend/tests/test_migrations.py`
2. `pytest backend/tests/test_models_metadata.py`
3. `pytest backend/tests/test_job_status_maintenance_service.py`
4. `pytest backend/tests/test_job_status_maintenance_api.py`
5. `pytest backend/tests/test_recommendation_candidate_filter.py`
6. `pytest backend/tests/test_job_api.py`

## 13. 风险与约束

1. 自动状态与人工覆盖最容易冲突，必须先锁定测试再改 service。
2. 如果把学生列表过滤误塞进 `/dev/jobs` 默认行为，可能影响现有调试用途；实现时应区分调试入口与真实消费入口。
3. 首期 `abnormal` 判定依赖 `JobSource.status`，不要在实现中偷偷扩大成“任意抓取失败就异常”。
4. 首期不做复杂历史状态修复；历史数据纠偏应通过维护任务逐步收敛，而不是 migration 强推。

## 14. 完成定义

满足以下条件即可视为本 issue 实现完成：

1. `jobs` 表新增状态治理字段并可通过测试验证
2. 单条和批量状态维护 service 可将职位推进到 `recruiting`、`closing_soon`、`closed`、`abnormal`
3. 手动 `offline` 与恢复自动状态可通过 API 调用完成
4. 手动下架后职位不会被推荐
5. `closed`、`offline`、`abnormal` 不出现在学生可见结果中
6. 自动任务写入 `TaskRun` / `TaskEvent`，人工状态变更写入 `ReviewAuditLog`
7. migration、模型、service、API、推荐过滤、查询回归测试通过

