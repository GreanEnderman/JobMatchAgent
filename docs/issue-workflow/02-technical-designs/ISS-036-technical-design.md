# ISS-036 建立候选职位来源池数据模型与状态机 Technical Design

## 已批准范围摘要

`ISS-036` 的目标是在现有正式 `JobSource` 之前增加 `DiscoveredSourceCandidate` 候选来源池，承接自动发现结果，并通过独立状态机、URL/domain 归一化、去重约束、基础查询/更新能力与测试，为后续 `ISS-037` 发现任务、`ISS-038` 验证任务、`ISS-039` 审核转正流程提供稳定基础。

本 issue 不实现自动发现、自动验证、审核页面、LLM 集成或正式抓取逻辑变更。

## 影响模块

1. `backend/app/models/enums.py`
2. `backend/app/models/jobs.py`
3. `backend/app/models/__init__.py`
4. `backend/migrations/versions/`
5. `backend/app/jobs/` 下新增候选来源 service / helper 模块
6. `backend/tests/test_models_metadata.py`
7. `backend/tests/test_migrations.py`
8. 新增候选来源 service / helper 单元测试

## 数据模型变更

### 1. 新增枚举

建议新增两个独立枚举，避免复用现有 `SourceStatus` 造成语义混淆：

1. `DiscoveredSourceCandidateStatus`
   - `NEW = "new"`
   - `VALIDATING = "validating"`
   - `PENDING_REVIEW = "pending_review"`
   - `APPROVED = "approved"`
   - `CONVERTED = "converted"`
   - `REJECTED = "rejected"`
2. `CandidateValidationStatus`
   - `NOT_STARTED = "not_started"`
   - `RUNNING = "running"`
   - `PASSED = "passed"`
   - `FAILED = "failed"`

设计原因：

1. `SourceStatus` 仅描述正式 `JobSource` 的运行状态，不适合表达候选池生命周期。
2. 将候选池生命周期状态与“最近一次验证结果”拆开，能支撑后续重复验证、人工审核和转正流程。

### 2. 新增 `DiscoveredSourceCandidate` 表

建议在 `backend/app/models/jobs.py` 中新增模型：

```text
DiscoveredSourceCandidate
```

字段设计：

1. `id: UUID`
2. `url: String(1000), not null`
   - 存储 canonicalized URL
3. `domain: String(255), not null`
   - 来自统一 domain extraction helper
4. `title: String(300) | None`
5. `source_type_guess: JobSourceType | None`
   - 与正式 `JobSourceType` 对齐，避免重复定义来源类型体系
6. `discovery_method: String(80), not null`
   - 当前先保持字符串，允许 `search`、`seed_expansion`、`directory`、`manual_seed`、`historical_feedback`
7. `discovery_query: Text | None`
8. `status: DiscoveredSourceCandidateStatus, not null`
   - 默认 `NEW`
9. `confidence_score: Integer, not null`
   - 默认 `0`
   - 约束区间 `0..100`
10. `validation_status: CandidateValidationStatus, not null`
    - 默认 `NOT_STARTED`
11. `sample_job_count: Integer, not null`
    - 默认 `0`
12. `rejection_reason: Text | None`
13. `last_checked_at: DateTime(timezone=True) | None`
14. `approved_job_source_id: UUID | None`
    - 外键指向 `job_sources.id`
15. `candidate_metadata: JSONB, not null`
    - 建议映射到数据库列名 `metadata`
16. `created_at` / `updated_at`

### 3. 表级约束与索引

建议增加：

1. `UniqueConstraint("url", name="uq_discovered_source_candidates_url")`
2. `Index("ix_discovered_source_candidates_status", "status")`
3. `Index("ix_discovered_source_candidates_domain", "domain")`
4. `Index("ix_discovered_source_candidates_source_type_guess", "source_type_guess")`
5. `Index("ix_discovered_source_candidates_confidence_score", "confidence_score")`
6. `Index("ix_discovered_source_candidates_last_checked_at", "last_checked_at")`
7. `Index("ix_discovered_source_candidates_validation_status", "validation_status")`
8. `Index("ix_discovered_source_candidates_approved_job_source_id", "approved_job_source_id")`
9. `CheckConstraint("confidence_score >= 0 AND confidence_score <= 100", name="ck_discovered_source_candidates_confidence_score_range")`
10. `CheckConstraint("sample_job_count >= 0", name="ck_discovered_source_candidates_sample_job_count_non_negative")`

说明：

1. 当前唯一键只约束 canonicalized `url`，因为 issue 已明确“`url` 唯一”。
2. 不再额外对 `(domain, path)` 建联合唯一约束，避免提前引入过强归并策略。
3. `approved_job_source_id` 允许为空，支持候选状态独立存在。

### 4. 与现有模型关系

1. `DiscoveredSourceCandidate.approved_job_source_id -> JobSource.id`
2. `JobSource` 增加反向 relationship：
   - `discovered_candidates: Mapped[list["DiscoveredSourceCandidate"]]`
3. 不与 `RawJob`、`Job`、`JobSourceMapping` 建直接关系

边界原因：

1. `ISS-036` 只负责候选池，不让未批准来源进入正式数据链路。
2. `RawJob` 和正式抓取仍只依赖 `JobSource`。

## API 变更

本 issue 不新增对外 HTTP API。

但建议新增 repo-internal service 接口，供后续任务和 API 层复用：

1. `create_or_get_discovered_source_candidate(...)`
2. `list_discovered_source_candidates(...)`
3. `get_discovered_source_candidate(...)`
4. `update_discovered_source_candidate_status(...)`
5. `mark_candidate_validation_result(...)`
6. `link_candidate_to_job_source(...)`

这些接口先保留在 service 层，不在本 issue 中开放路由，避免过早暴露未完成流程。

## 前端变更

无。

## 异步任务变更

本 issue 不实现新的异步任务，但数据设计必须兼容 `task_runs` / `task_events` 的接入方式。

兼容点：

1. `ISS-037` 创建发现任务时，`TaskRun.related_entity_type` 可使用 `discovered_source_candidate_batch` 或任务级实体，不需要本 issue 新增字段。
2. `ISS-038` 验证单个候选来源时，`TaskRun.related_entity_type = "discovered_source_candidate"`，`related_entity_id = candidate.id`。
3. `last_checked_at`、`validation_status`、`confidence_score`、`sample_job_count`、`rejection_reason` 由后续验证任务更新。

## AI 能力变更

无。

## 权限与状态流转

### 1. 候选来源状态机

允许流转：

```text
new -> validating
validating -> pending_review
validating -> rejected
pending_review -> approved
pending_review -> rejected
approved -> converted
approved -> rejected
rejected -> validating
```

约束说明：

1. `new`
   - 刚创建候选，尚未执行验证
2. `validating`
   - 有验证任务在处理
3. `pending_review`
   - 自动验证通过或部分通过，等待运营/策略确认
4. `approved`
   - 已获人工批准，可转正式来源
5. `converted`
   - 已绑定正式 `JobSource`
6. `rejected`
   - 自动验证失败或人工拒绝

### 2. `status` 与 `validation_status` 的协同规则

1. 新建候选时：
   - `status = NEW`
   - `validation_status = NOT_STARTED`
2. 开始验证时：
   - `status = VALIDATING`
   - `validation_status = RUNNING`
3. 验证通过时：
   - `status = PENDING_REVIEW`
   - `validation_status = PASSED`
4. 验证失败时：
   - `status = REJECTED`
   - `validation_status = FAILED`
5. 人工批准时：
   - `status = APPROVED`
   - `validation_status` 保持最近一次结果，不回退
6. 转正式来源时：
   - `status = CONVERTED`
   - `approved_job_source_id` 必填

### 3. Service 级状态保护

建议 service 层统一校验非法流转，禁止：

1. `converted` 回退到其他状态
2. 在 `approved_job_source_id is None` 时写入 `CONVERTED`
3. 在 `status = NEW` 或 `VALIDATING` 时提前绑定 `approved_job_source_id`
4. 未经过 canonicalization 的原始 URL 直接入库

## 错误处理

建议新增 `CandidateServiceError`，与现有 `JobServiceError` 分离。

建议错误码：

1. `candidate_invalid_url`
2. `candidate_url_exists`
3. `candidate_not_found`
4. `candidate_status_transition_not_allowed`
5. `candidate_confidence_score_invalid`
6. `candidate_sample_job_count_invalid`
7. `candidate_conversion_requires_job_source`
8. `candidate_job_source_link_conflict`

错误策略：

1. URL 非法或无法提取 domain 时，直接拒绝创建。
2. 遇到重复 URL 时，默认返回已有记录而不是抛错，供发现任务幂等复用。
3. 若显式走“严格创建”接口，可抛 `candidate_url_exists`。

## 可观察性与审计

本 issue 不强制写入 `TaskRun` 或 `ReviewAuditLog`，但需要为后续 issue 预留稳定挂点：

1. 自动发现/验证任务使用 `TaskRun` 与 `TaskEvent` 记录任务过程。
2. `approved`、`rejected`、`converted` 这类人工或半人工状态变更，后续 `ISS-039` 应通过 `write_review_audit_log(...)` 记录。
3. `candidate_metadata` 允许保留发现上下文、验证摘要、原始 query、规则命中信息，但不得替代结构化主字段。

## 测试计划

### 1. 模型与元数据测试

1. `Base.metadata` 包含 `discovered_source_candidates`
2. 标准列 `id` / `created_at` / `updated_at` 存在
3. 外键 `approved_job_source_id -> job_sources.id` 注册正确

### 2. 迁移测试

1. 新迁移可在空库执行
2. 新表、索引、唯一约束、检查约束存在

### 3. Service 测试

1. 可创建候选来源
2. URL canonicalization 后可去重
3. 支持按 `status`、`domain`、`source_type_guess` 查询
4. 合法状态流转成功
5. 非法状态流转失败
6. `approved -> converted` 时必须提供 `JobSource.id`
7. 重新验证 `rejected -> validating` 成功

### 4. Helper 测试

1. `w3lib` canonicalization 对 scheme、host、path、query 排序生效
2. 可过滤常见 tracking query 参数
3. `tldextract` 可稳定提取 domain
4. 无效 URL 会抛出明确错误

## 实现清单

1. 在 `backend/app/models/enums.py` 新增候选来源状态枚举与验证状态枚举。
2. 在 `backend/app/models/jobs.py` 新增 `DiscoveredSourceCandidate` 模型及与 `JobSource` 的 relationship。
3. 在 `backend/app/models/__init__.py` 导出新模型。
4. 新增 Alembic migration `0007_add_discovered_source_candidates_schema.py`。
5. 在 `backend/app/jobs/` 下新增 URL/domain helper 模块，统一封装 canonicalization 与 extraction。
6. 新增候选来源 service 模块，提供创建、查询、状态更新、绑定正式来源等接口。
7. 补充模型元数据测试、迁移测试、service 测试、helper 测试。

## 剩余风险

1. `discovery_method` 当前用字符串而非 enum，灵活但约束较弱；如果后续方法集合稳定，可再收敛为 enum。
2. canonicalization 规则一旦发布，后续调整可能影响去重语义；实现时需要在 helper 测试里锁定行为。
3. `approved` 与 `converted` 拆分会让状态更清晰，但要求 `ISS-039` 明确“批准”和“创建正式 JobSource”是两个动作。
4. 若未来需要保留同一 URL 的多次发现记录，则当前“`url` 唯一”策略会限制历史追踪；现阶段按 issue 要求优先保证幂等与简洁。
