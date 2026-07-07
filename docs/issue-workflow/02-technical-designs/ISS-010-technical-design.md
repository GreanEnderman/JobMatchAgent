# ISS-010 Technical Design：实现职位去重与多来源映射

## 1. Issue 信息

- Issue ID: `ISS-010`
- 标题: 实现职位去重与多来源映射
- 依赖: `ISS-008`
- 已批准范围来源:
  - `docs/issue-workflow/01-issue-briefs/ISS-010-brief.md`
  - `docs/base/Issues.md`
  - `backend/app/models/jobs.py`
  - `backend/app/jobs/standardization.py`
  - `backend/app/jobs/job_queries.py`
  - `backend/app/jobs/router.py`
  - `backend/app/recommendations/candidates.py`
  - `backend/app/models/observability.py`

## 2. 已批准范围摘要

本 issue 的目标是在 `ISS-008` 建立的标准化职位主数据之上，补齐职位去重与多来源归并能力，确保：

1. 同一职位跨不同来源抓取后，可识别为一个 primary job 与若干 duplicate jobs。
2. primary job 可聚合多个来源链接与原始记录，而不是只保留单一 `primary_raw_job_id`。
3. duplicate job 不进入主列表重复展示，也不进入推荐候选集合。
4. 运营侧可以查看重复原因，并可人工修正误判 / 漏判。

本期仍采用规则相似度，不引入 embedding 检索或 AI 判重。

## 3. 设计决策摘要

本设计做以下核心决策：

1. **保留 `Job` 作为唯一标准职位主表**，不新增第二张“canonical jobs”主表。
2. **保留 `duplicate_of_job_id` 作为 duplicate 指向 primary 的主关系**，继续复用现有推荐过滤逻辑。
3. **新增 `job_source_mappings` 表承载 primary job 与多来源 `RawJob` 的聚合映射**，不复用 `JobRawJobLink` 直接承载全部语义。
4. **新增 `job_duplicate_reviews` 表承载规则判重结果、人工覆盖状态与重复原因摘要**，避免把关键审计信息写进 `jobs.metadata`。
5. **去重执行时机放在 `standardize_raw_job()` 成功 upsert `Job` 之后同步执行**，形成 `standardization -> dedup` 的串行链路。
6. **primary 选择采用稳定规则**：已有人工指定 primary 优先，其次按来源优先级、发布时间、抓取时间、创建时间排序。
7. **duplicate job 仍保留实体记录**，用于审计、人工纠错和来源追溯，但默认不出现在主列表。
8. **人工修正采用显式 API + `ReviewAuditLog` 审计**，不依赖直接改数据库字段。

这样设计的原因是：

1. 现有 `Job`、`RawJob`、`JobRawJobLink`、`duplicate_of_job_id` 已覆盖主干模型，增量扩展比重构更小、更可回滚。
2. `JobRawJobLink` 当前更适合表达“某个 job 与 raw source 有关联”，但不适合承载“是否主来源、是否重复来源、去重原因、人工确认状态”等业务语义。
3. `ReviewAuditLog` 已存在，适合作为人工修正审计出口；但“系统判重记录”仍需要独立业务表，便于查询和重算。
4. 同步去重能保证主列表和推荐候选读取到的 `Job` 状态尽快一致，避免后处理任务带来可见窗口期重复。

## 4. 受影响模块

### 4.1 后端模块

- `backend/app/models/jobs.py`
- `backend/app/models/observability.py`
- 新增 `backend/app/jobs/deduplication.py`
- `backend/app/jobs/standardization.py`
- `backend/app/jobs/job_queries.py`
- `backend/app/jobs/router.py`
- `backend/app/recommendations/candidates.py`
- `backend/tests/`

### 4.2 数据与迁移

- 新增 Alembic migration，创建：
  - `job_source_mappings`
  - `job_duplicate_reviews`
  - 必要索引与唯一约束

### 4.3 后续消费模块

- 学生职位列表
- 推荐候选过滤
- 运营排查 / 人工修正入口
- 后续 embedding 去重增强

## 5. 数据模型设计

## 5.1 保留并继续使用 `Job.duplicate_of_job_id`

`Job` 继续作为标准职位业务主表。

字段语义保持：

1. `duplicate_of_job_id is null`：该职位当前是 primary job，或尚未被判定为 duplicate。
2. `duplicate_of_job_id = <primary_job_id>`：该职位被视为 duplicate job。

补充约束：

1. duplicate job 不允许指向自己。
2. duplicate job 不允许再作为其他 duplicate 的 parent；链路必须被压平到最终 primary job。
3. 当职位被标记为 duplicate 时，`quality_status` 统一更新为 `JobQualityStatus.DUPLICATE`。
4. 如人工取消 duplicate，需将 `duplicate_of_job_id` 清空，并重新评估 `quality_status` 是否回到 `normal` / `incomplete` / `expired`。

## 5.2 新增 `job_source_mappings`

用途：表达 primary job 与多个来源 `RawJob` / source URL 的稳定映射，用于“主职位保留多个来源链接”。

建议字段：

```text
id UUID PK
primary_job_id UUID FK jobs.id NOT NULL
raw_job_id UUID FK raw_jobs.id NOT NULL
source_id UUID FK job_sources.id NOT NULL
source_url VARCHAR(1000) NOT NULL
is_primary_source BOOLEAN NOT NULL DEFAULT false
mapping_type VARCHAR(40) NOT NULL DEFAULT "source"
is_active BOOLEAN NOT NULL DEFAULT true
dedup_review_id UUID FK job_duplicate_reviews.id NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

约束与索引：

1. `UNIQUE(primary_job_id, raw_job_id)`
2. `UNIQUE(raw_job_id)`：一个 `RawJob` 只能映射到一个当前 primary job
3. `INDEX(primary_job_id)`
4. `INDEX(source_id)`
5. `INDEX(source_url)`
6. `INDEX(dedup_review_id)`

字段语义：

1. `primary_job_id`：该来源最终归属于哪个 primary job。
2. `raw_job_id`：具体原始抓取记录。
3. `source_url`：冗余保存，便于不 join `raw_jobs` 也能直接列出来源链接。
4. `is_primary_source`：该来源是否对应当前 primary job 的“主来源记录”。
5. `mapping_type`：首期固定为 `source`，为未来扩展 `manual_merge`、`embedding_match` 预留。
6. `dedup_review_id`：如果该来源是通过一次判重归并进入 primary，可回指对应 review。

与 `JobRawJobLink` 的关系：

1. `JobRawJobLink` 继续保留，维持现有标准化链路兼容。
2. `job_source_mappings` 是 ISS-010 引入的新业务真相表。
3. 后续主列表详情、运营查询、多来源链接展示优先读取 `job_source_mappings`。

## 5.3 新增 `job_duplicate_reviews`

用途：表达一次“职位 A 与职位 B 被判定为重复或不重复”的业务结论，并保存规则命中详情、人工覆盖状态与可解释原因。

建议字段：

```text
id UUID PK
primary_job_id UUID FK jobs.id NOT NULL
duplicate_job_id UUID FK jobs.id NOT NULL
decision VARCHAR(40) NOT NULL
decision_source VARCHAR(40) NOT NULL
status VARCHAR(40) NOT NULL
score INTEGER NOT NULL DEFAULT 0
matched_signals JSONB NOT NULL DEFAULT []
reason_summary JSONB NOT NULL DEFAULT {}
review_notes TEXT NULL
reviewed_by_user_id UUID FK users.id NULL
reviewed_at TIMESTAMPTZ NULL
superseded_by_review_id UUID FK job_duplicate_reviews.id NULL
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

建议受控值：

- `decision`
  - `duplicate`
  - `not_duplicate`
- `decision_source`
  - `rule`
  - `manual`
  - `embedding`
- `status`
  - `active`
  - `superseded`
  - `reverted`

约束与索引：

1. `UNIQUE(primary_job_id, duplicate_job_id, status='active')`
2. `CHECK(primary_job_id <> duplicate_job_id)`
3. `INDEX(primary_job_id)`
4. `INDEX(duplicate_job_id)`
5. `INDEX(decision_source)`
6. `INDEX(status)`
7. `INDEX(reviewed_by_user_id)`

字段语义：

1. `score`：规则打分结果，首期取 0-100。
2. `matched_signals`：命中的规则 key 列表，例如 `["same_company","same_title","same_city","description_similarity_high"]`。
3. `reason_summary`：结构化摘要，适合 API 直接返回，例如：
   - `company_match: true`
   - `title_match: true`
   - `city_match: true`
   - `description_similarity: 0.92`
   - `source_url_match: false`
4. `decision_source=manual` 时，表示运营人工覆盖了规则结果。
5. `superseded_by_review_id` 用于形成修订链，避免覆盖原审计记录。

## 5.4 主列表与详情读取策略

主列表默认只返回 canonical 结果：

1. `duplicate_of_job_id is null`
2. 或显式 `include_duplicates=true` 时返回全部

职位详情需要补充：

1. primary job 的 `source_mappings`
2. duplicate job 的 `duplicate_of_job_id`
3. 当前生效的 duplicate reasons
4. 是否存在人工覆盖

## 6. 规则去重设计

## 6.1 去重输入

每次只对“刚完成标准化的一个 `Job`”执行去重评估，输入包括：

1. 当前 `job`
2. 与其同城或同公司候选的其他 `Job`
3. 当前 job 关联的 `RawJob`
4. 候选 job 已存在的 `job_source_mappings`

候选集筛选规则：

1. 不比较自己。
2. 只比较 `duplicate_of_job_id is null` 的 primary job，避免 duplicate 链式放大。
3. 仅比较 `company_name` 相同或 `title` 高度相似的职位。
4. 城市不一致时默认降权，不直接进入高优先 duplicate。

## 6.2 规则信号

首期规则信号包括：

1. `same_company`
2. `same_title`
3. `normalized_title_match`
4. `same_city`
5. `same_source_url`
6. `description_similarity_high`
7. `description_similarity_medium`

建议的标准化方式：

1. 公司名：复用 `standardization.py` 的公司名清洗。
2. 标题：小写、去空白、去常见括号噪声、统一 `intern/internship/实习` 等轻量词形。
3. 城市：直接使用标准化后的 `city`。
4. 描述：去空白后基于 token overlap 或 `difflib.SequenceMatcher` 做规则相似度，避免引新依赖。
5. 来源 URL：完全相同直接强信号；同域名不同路径不直接视为重复。

## 6.3 首期打分策略

建议使用可解释整数分：

```text
same_company = +30
same_title = +30
normalized_title_match = +20
same_city = +15
same_source_url = +40
description_similarity_high = +20
description_similarity_medium = +10
```

判定阈值建议：

1. `score >= 75` 且 `same_company` 为真：判定 `duplicate`
2. `same_source_url` 且 `same_company`：直接判定 `duplicate`
3. `same_company + same_title + same_city` 命中时，即使描述缺失，也可判定 `duplicate`
4. 仅标题相似但公司不同：判定 `not_duplicate`

说明：

1. 分数不是排序能力，而是为了保存审计可解释性。
2. 阈值应做成 `deduplication.py` 内集中常量，便于后续调参。

## 6.4 描述相似度实现

首期不引入新依赖，优先使用标准库或现有工具完成：

1. 先对 description 做 lower / trim / collapse whitespace。
2. 若文本长度过短，例如 `< 30` 字符，不作为强相似信号。
3. 使用 `SequenceMatcher.ratio()` 或基于词集合的 Jaccard overlap。
4. 阈值建议：
   - `>= 0.85`：`description_similarity_high`
   - `>= 0.70 and < 0.85`：`description_similarity_medium`

## 6.5 primary 选择规则

当新 job 与已有 primary job 判定重复时，确定哪个保留为 primary：

1. 已有人工指定 primary 的记录优先，不被规则自动翻转。
2. 若其中一个已有多个 `job_source_mappings`，优先保留映射更多的作为 primary。
3. 否则按来源优先级较高的 `JobSource.priority` 选 primary。
4. 若仍相同，按 `publish_time` 更早者优先。
5. 若 `publish_time` 不可用，按 `RawJob.fetched_at` 更早者优先。
6. 最后按 `Job.created_at` 更早者优先。

规则目标：

1. primary 稳定，不因后来抓到 duplicate 就频繁翻转。
2. 尽量让高质量来源成为对外展示主记录。

## 7. 服务与模块边界

## 7.1 新增 `backend/app/jobs/deduplication.py`

职责：

1. 定义规则信号与相似度函数。
2. 构建候选集查询。
3. 计算 duplicate score 与 matched signals。
4. 创建 / 更新 `job_duplicate_reviews`。
5. 写入 `Job.duplicate_of_job_id` 与 `quality_status=duplicate`。
6. 维护 `job_source_mappings`。
7. 提供人工覆盖服务函数。

建议入口：

```text
deduplicate_job(session, job_id: UUID, *, now: datetime) -> JobDedupResult
merge_duplicate_job(session, primary_job_id: UUID, duplicate_job_id: UUID, *, review_source: str) -> None
override_duplicate_decision(session, duplicate_job_id: UUID, primary_job_id: UUID | None, actor_user_id: UUID, reason: str) -> JobDedupResult
list_job_duplicate_reviews(session, job_id: UUID) -> list[JobDuplicateReview]
```

## 7.2 修改 `standardization.py`

在 `standardize_raw_job()` 成功 upsert `Job` 后增加一步：

1. 确保该 `RawJob` 至少存在一条 `job_source_mappings`
2. 调用 `deduplicate_job(session, job.id, now=now)`
3. dedup 完成后再 `flush`

执行顺序：

1. 标准化得到 `Job`
2. 创建 / 更新 `JobRawJobLink`
3. 创建 / 更新 `job_source_mappings`
4. 运行 dedup
5. 返回最终 primary 或当前 job

返回值策略：

1. 若当前 job 被判定为 duplicate，`standardize_raw_job()` 仍返回当前 job 实体，避免语义突变。
2. 调用方若需要 canonical job，可读取 dedup result 中的 `primary_job_id`。

## 7.3 修改 `job_queries.py`

列表查询默认过滤 duplicate：

1. 默认追加 `Job.duplicate_of_job_id.is_(None)`
2. 允许新增参数 `include_duplicates: bool = False`
3. 若用户按 `quality_status=duplicate` 显式查询，可返回 duplicate 记录

详情查询增强：

1. `get_job()` 需要 `selectinload` 预加载：
   - `source_mappings`
   - duplicate review
   - 如为 duplicate，则可加载其 primary job 简要信息

## 7.4 修改 `router.py`

建议新增开发态 API：

1. `GET /dev/jobs/{job_id}/sources`
   - 返回某个 primary job 的多来源链接
2. `GET /dev/jobs/{job_id}/duplicate-reviews`
   - 返回去重原因、matched signals、人工覆盖状态
3. `POST /dev/jobs/{job_id}/dedup/override`
   - 人工指定该 job 为 duplicate 或取消 duplicate

建议新增字段到 `JobDetailResponse`：

1. `duplicate_of_job_id`
2. `is_duplicate`
3. `source_mappings`
4. `duplicate_reasons`
5. `manual_review_status`

## 8. 人工修正设计

## 8.1 人工操作类型

首期支持三类人工修正：

1. 指定 duplicate：
   - 把某个 job 合并到某个 primary job
2. 取消 duplicate：
   - 清除 `duplicate_of_job_id`
3. 改主记录：
   - 在两个已归并职位中重新指定 primary

## 8.2 人工修正写入规则

人工操作时：

1. 创建一条新的 `job_duplicate_reviews`，`decision_source=manual`
2. 将旧的 active review 标记为 `superseded`
3. 更新 `Job.duplicate_of_job_id`
4. 更新 duplicate / primary 两侧的 `job_source_mappings`
5. 写入 `ReviewAuditLog`

`ReviewAuditLog.action_type` 建议值：

1. `job_duplicate_marked_manual`
2. `job_duplicate_reverted_manual`
3. `job_duplicate_primary_changed_manual`

## 8.3 改主记录时的数据调整

如果人工把原 duplicate 改成新的 primary：

1. 原 primary 的 `duplicate_of_job_id` 改为新 primary id
2. 所有归属原 primary 的 `job_source_mappings.primary_job_id` 批量转移到新 primary
3. 所有指向原 primary 的 duplicate job 全部重写为新 primary id
4. 原 primary 的 `quality_status` 更新为 `duplicate`
5. 新 primary 的 `duplicate_of_job_id` 清空

该过程必须在同一事务中完成。

## 9. 权限与状态流转

本 issue 不引入复杂 RBAC，只保留接口边界：

1. 学生侧与推荐链路只读取 canonical jobs。
2. 运营修正接口默认视为后台 / dev / admin 使用。
3. 只有人工修正操作写 `ReviewAuditLog`。

状态流转：

1. `normal/incomplete/expired` -> `duplicate`
2. `duplicate` -> `normal/incomplete/expired` 仅能通过人工取消 duplicate 或系统重算恢复

## 10. 错误处理

新增错误码建议：

1. `job_not_found`
2. `primary_job_not_found`
3. `duplicate_job_not_found`
4. `duplicate_self_reference`
5. `duplicate_primary_is_duplicate`
6. `duplicate_review_not_found`
7. `duplicate_override_conflict`
8. `duplicate_mapping_inconsistent`

错误处理原则：

1. 若 dedup 失败，不回滚已完成的标准化主记录写入会导致状态不一致，因此首期建议整个 `standardize + dedup` 放在同一事务里，失败则整体回滚。
2. 若人工修正时发现链路不一致，返回冲突错误并拒绝部分更新。

## 11. 可观测性与审计

## 11.1 业务审计

通过 `job_duplicate_reviews` 记录：

1. 系统为什么判重
2. 分数与命中信号
3. 是否被人工覆盖

通过 `ReviewAuditLog` 记录：

1. 谁改了判重结果
2. 修改前后摘要
3. 修改理由

## 11.2 推荐侧验证

`backend/app/recommendations/candidates.py` 当前已在以下条件排除 duplicate：

1. `job.status == JobStatus.DUPLICATE`
2. `job.duplicate_of_job_id is not None`

本 issue 至少维持第二条成立；是否需要同步把 `status` 改为 `duplicate` 可在实现中保持现状最小化，不强依赖。

## 11.3 后续 embedding 扩展预留

在 `job_duplicate_reviews.decision_source` 中预留 `embedding`。

后续增强时：

1. embedding 只新增候选信号或辅助分值
2. 结果仍统一落到 `job_duplicate_reviews`
3. 人工覆盖流程不变

## 12. 测试计划

## 12.1 单元测试

新增测试覆盖：

1. 同公司、同岗位、同城市、描述高相似时判为 duplicate
2. 同标题但不同公司时不判重
3. 同公司同岗位但不同城市时不达阈值
4. `job_source_mappings` 会为 primary 聚合多个来源
5. 人工取消 duplicate 后，`duplicate_of_job_id` 清空且 review 被 supersede
6. 改 primary 时，关联 mapping 全部迁移

## 12.2 服务测试

1. `standardize_raw_job()` 后触发 dedup
2. duplicate job 不进入 `list_jobs()` 默认列表
3. `include_duplicates=true` 时可查到 duplicate
4. 详情接口返回重复原因与来源映射

## 12.3 推荐回归测试

补充或更新：

1. `test_recommendation_candidate_filter.py`
2. `test_pilot_dataset_integration.py`

验证：

1. duplicate job 不进入推荐候选
2. primary job 仍保留来源映射

## 12.4 迁移测试

1. 新 migration 可创建两张新表
2. 约束与索引存在
3. 与现有 `jobs`、`raw_jobs`、`users` 外键关系正常

## 13. 实施清单

1. 在 `jobs.py` 增加 `JobSourceMapping`、`JobDuplicateReview` 模型与关系定义。
2. 创建 Alembic migration。
3. 新增 `deduplication.py`，实现规则判重、primary 选择、多来源映射维护、人工覆盖服务。
4. 修改 `standardization.py`，接入 dedup 流程。
5. 修改 `job_queries.py`，默认过滤 duplicate，并支持运营查询开关。
6. 修改 `router.py`，增加重复原因与人工修正 API。
7. 增加模型、服务、API、推荐过滤测试。

## 14. 剩余风险

1. 规则相似度首期只适合明显重复，难以覆盖公司别名、不同语言标题、城市缩写等复杂场景。
2. `JobRawJobLink` 与 `job_source_mappings` 在短期内会并存，需要在实现中明确谁是读取真相源，避免双写漂移。
3. 同步 dedup 会让标准化链路变重，但首期数据量可控，优先换取一致性；若后续吞吐变大，再评估独立任务化。
4. 人工改主记录涉及批量关系重写，事务边界与测试必须足够严格。
