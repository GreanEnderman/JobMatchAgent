# ISS-039 候选来源审核与转正式来源 Technical Design

## 已批准范围摘要

`ISS-039` 的目标是在 `ISS-036` 候选来源池与 `ISS-038` 自动验证任务之上，补齐运营审核闭环：让运营可以查看候选来源列表与详情、执行批准/拒绝/重新验证动作，并将已批准候选转换为正式 `JobSource`，随后继续进入现有采集链路。

本 issue 不实现自动发现任务、不重写自动验证任务、不直接写入 `RawJob`、不引入批量审核，也不扩展 `ISS-041` 的混合抓取能力。首版重点是“受控审核入口 + 幂等转换动作 + 可追踪状态与反馈”。

## 影响模块

1. `backend/app/jobs/router.py`
2. `backend/app/jobs/discovered_source_service.py`
3. `backend/app/jobs/service.py`
4. `backend/app/models/jobs.py`
5. `backend/app/models/enums.py`
6. `backend/app/models/observability.py` 或现有审核日志落点
7. `backend/tests/test_discovered_source_service.py`
8. 新增候选来源 API 测试文件
9. `frontend/app/operator/job-sources/page.tsx`
10. 新增 `frontend/app/operator/source-candidates/page.tsx`
11. 新增 `frontend/app/operator/source-candidates/[candidateId]/page.tsx`
12. `frontend/tests/`

## 数据模型变更

### 1. 复用现有 `DiscoveredSourceCandidate`

`ISS-036` 已落地 `DiscoveredSourceCandidate`、`DiscoveredSourceCandidateStatus`、`CandidateValidationStatus` 以及 `approved_job_source_id` 外键。本 issue 不新增新的核心表结构，首版以复用现有模型为主。

已存在并将被本 issue 直接消费的字段：

1. `status`
2. `validation_status`
3. `confidence_score`
4. `sample_job_count`
5. `rejection_reason`
6. `last_checked_at`
7. `approved_job_source_id`
8. `candidate_metadata`

### 2. `candidate_metadata` 的读写约定

为支撑详情页展示，约定将 `ISS-038` 的验证摘要继续沉淀到 `candidate_metadata` 中，但不把它替代为新的结构化列。建议首版读取以下可选键：

1. `validation_summary`
2. `sample_jobs`
3. `page_title`
4. `content_signals`
5. `failure_signals`
6. `latest_task_run_id`
7. `latest_task_events`

设计原因：

1. 当前详情页需要样本职位、验证摘要与失败线索，但这些更适合作为验证任务产物，而不是新的长期主字段。
2. 先使用 `candidate_metadata` 可以避免在 `ISS-039` 引入额外 migration，保持审核入口首版聚焦。

### 3. `JobSource` 转换默认值

当候选转换为新的正式 `JobSource` 时，沿用现有 `job_sources` 表结构，字段默认策略如下：

1. `name`
   - 默认取候选 `title`
   - 无 `title` 时回退到 `domain`
   - 前端允许运营编辑
2. `source_type`
   - 默认取 `source_type_guess`
   - 若为空，要求运营手动选择
3. `base_url`
   - 固定取候选 `url`
   - 首版前端展示为只读，避免偏离 canonicalized URL
4. `priority`
   - 默认 `100`
5. `crawl_frequency`
   - 默认 `daily`
   - 允许运营修改为空或其他值
6. `status`
   - 新建时强制为 `inactive`

## API 变更

### 1. 路由落点

候选来源 API 继续放在 `backend/app/jobs/router.py`，与现有 `/dev/job-sources`、`/dev/source-validation/run` 保持同一开发态运营路由风格，而不是新开独立 router。

### 2. 新增读取接口

#### `GET /dev/source-candidates`

用途：列表页读取候选来源。

建议 query 参数：

1. `status: DiscoveredSourceCandidateStatus | None`
2. `domain: str | None`
3. `source_type_guess: JobSourceType | None`
4. `validation_status: CandidateValidationStatus | None`
5. `min_confidence_score: int | None`
6. `max_confidence_score: int | None`
7. `sort: str = "last_checked_at_desc"`
8. `limit: int = 50`
9. `offset: int = 0`

建议响应字段：

1. `id`
2. `url`
3. `domain`
4. `title`
5. `source_type_guess`
6. `status`
7. `validation_status`
8. `confidence_score`
9. `sample_job_count`
10. `rejection_reason`
11. `last_checked_at`
12. `approved_job_source_id`
13. `created_at`

实现说明：

1. `list_discovered_source_candidates()` 当前只支持 `status`、`domain`、`source_type_guess`，本 issue 需要扩展 query dataclass 与 SQLAlchemy 过滤条件。
2. 排序首版建议支持：
   - `last_checked_at_desc`
   - `confidence_desc`
   - `created_at_desc`
3. 返回分页对象比直接返回数组更稳妥，便于后续批量审核和长列表扩展。若要最小改动，也可先返回数组并在 Step 3 明确前端限制。

#### `GET /dev/source-candidates/{candidate_id}`

用途：详情页读取候选来源全量信息。

建议响应结构：

1. `candidate`
2. `validation_summary`
3. `sample_jobs`
4. `latest_events`
5. `approved_job_source`

其中：

1. `candidate` 为基础字段序列化结果
2. `validation_summary` 来自 `candidate_metadata.validation_summary`
3. `sample_jobs` 来自 `candidate_metadata.sample_jobs`
4. `latest_events` 首版可来自 `candidate_metadata.latest_task_events`；若当前已有 `task_events` 查询 helper，也可直接查最近 10 条
5. `approved_job_source` 在 `approved_job_source_id` 非空时返回简要信息，供页面跳转 `/operator/job-sources/[sourceId]`

### 3. 新增动作接口

#### `POST /dev/source-candidates/{candidate_id}/approve`

用途：把 `pending_review` 候选标记为 `approved`。

请求体：

```json
{}
```

服务层动作：

1. 校验候选存在
2. 校验当前状态必须是 `pending_review`
3. 调用 `update_discovered_source_candidate_status(..., status=APPROVED)`
4. 写入审核日志

#### `POST /dev/source-candidates/{candidate_id}/reject`

用途：拒绝候选来源。

请求体：

```json
{
  "reason": "string"
}
```

规则：

1. 允许状态：`new`、`pending_review`、`approved`
2. `reason` 必填，首版限制长度，例如 `1..500`
3. 调用 service 更新 `status=REJECTED`，并回写 `rejection_reason`
4. 对 `approved` -> `rejected` 保持允许，与现有状态机一致

注意：

1. 当前 `ALLOWED_STATUS_TRANSITIONS` 不允许 `new -> rejected`，但 issue 与前端稿都期望支持对未验证或待审核候选执行拒绝。因此 Step 3 需要扩展状态机，显式允许：
   - `new -> rejected`
2. 是否允许 `validating -> rejected` 首版不支持，避免与正在运行的异步任务冲突

#### `POST /dev/source-candidates/{candidate_id}/validate`

用途：重新验证候选来源。

请求体：

```json
{}
```

服务层动作：

1. 校验状态允许重新验证
2. 调用现有 `enqueue_source_validation_run()`，传入单个 `candidate_id`
3. 不同步执行验证逻辑，只负责入队并返回 `task_id` / `task_run_id`

允许状态：

1. `new`
2. `rejected`
3. `pending_review`

设计说明：

1. 当前 `source_validation.py` 默认加载 `new` 与 `rejected` 候选，本 issue 需要扩展为支持显式传入 `candidate_ids` 时不受默认状态筛选限制，或在 router/service 层提前做状态校验。
2. 对 `pending_review` 开放重新验证是为了让运营手动刷新证据，而不是强制先拒绝再重试。
3. `approved` 与 `converted` 不开放重新验证，避免形成“已通过人工确认却又回到待定”的模糊状态。

#### `POST /dev/source-candidates/{candidate_id}/convert-to-job-source`

用途：把候选来源转换为正式 `JobSource`，或绑定已有 `JobSource`。

请求体：

```json
{
  "name": "string",
  "source_type": "company_careers",
  "priority": 100,
  "crawl_frequency": "daily"
}
```

规则：

1. 只允许 `approved` 或 `pending_review`
2. 若当前是 `pending_review`，接口内先执行批准，再执行转换
3. 先按 canonicalized `candidate.url` 查找 `JobSource.base_url`
4. 若存在：
   - 直接绑定已有 `JobSource.id`
   - 候选状态更新为 `converted`
   - 返回 `created=false`
5. 若不存在：
   - 调用现有 `create_job_source()` 创建新的 `JobSource`
   - 强制 `status=inactive`
   - 再调用 `link_candidate_to_job_source()`
   - 返回 `created=true`

建议响应：

1. `candidate_id`
2. `job_source`
3. `created`
4. `status`

设计原因：

1. 转换动作是本 issue 最关键的幂等点，必须优先以 `base_url` 去重，避免正式来源重复。
2. 允许 `pending_review` 直接转换，可以减少页面上的多一步点击；但服务层仍要显式记录“批准 + 转换”两个审计动作。

## 前端变更

### 1. 新增入口与复用样式

复用现有 `frontend/app/operator/job-sources/page.tsx` 的 `ops-shell`、`ops-hero`、`source-card`、`source-table` 样式语言，不引入新的设计系统。

在 `/operator/job-sources` 页的“运营入口”卡片中新增：

1. `候选来源审核` -> `/operator/source-candidates`

### 2. 列表页 `frontend/app/operator/source-candidates/page.tsx`

页面职责：

1. 展示候选来源摘要
2. 支持筛选与排序
3. 提供跳转详情页
4. 提供轻量动作：批准、重新验证
5. 拒绝与转换动作主要放详情页，降低误操作

组件结构建议：

1. 顶部摘要卡
2. 筛选表单
3. 列表表格
4. 空态 / 错误态

数据获取方式：

1. 采用 server component + `fetch(..., { cache: "no-store" })`
2. 筛选条件通过 `searchParams` 驱动
3. 动作用 server action 提交后 `revalidatePath("/operator/source-candidates")`

列表字段：

1. URL
2. Domain
3. `source_type_guess`
4. `status`
5. `confidence_score`
6. `sample_job_count`
7. `validation_status`
8. `last_checked_at`
9. `rejection_reason`
10. 操作列

### 3. 详情页 `frontend/app/operator/source-candidates/[candidateId]/page.tsx`

页面职责：

1. 展示候选基础信息
2. 展示验证摘要与样本职位
3. 展示最近审核/任务事件
4. 承载拒绝、重新验证、转正式来源动作

建议区块：

1. 返回导航
2. 基础信息卡
3. 验证摘要卡
4. 样本职位表
5. 审核动作卡
6. 审计事件卡
7. 已关联正式来源卡

转正式来源表单：

1. `name`
2. `source_type`
3. `priority`
4. `crawl_frequency`
5. 只读展示 `base_url`

交互规则：

1. `converted` 时隐藏审核动作，只展示已关联 `JobSource`
2. `validating` 时禁用所有审核按钮
3. `approved` 时突出“转正式来源”
4. 提交成功后：
   - 转换成功跳回当前页并展示关联结果
   - 或直接 `redirect("/operator/job-sources/{sourceId}")`，二选一

### 4. 前端错误与状态反馈

1. 列表加载失败：显示“候选来源加载失败”
2. 详情加载失败：显示“候选来源不存在或读取失败”
3. 动作失败：显示后端错误码友好的中文文案
4. 空态：
   - 无数据
   - 筛选无结果
   - 无样本职位

## 异步任务变更

### 1. 重新验证只做入队

`ISS-039` 不改写验证任务核心逻辑，只复用现有 `enqueue_source_validation_run()`。

### 2. `source_validation.py` 的兼容调整

为支持运营端“重新验证”体验，需要在 Step 3 中做一项小型兼容改造：

1. 当 `candidate_ids` 非空时：
   - 优先按传入 ID 加载候选
   - 不再套用默认“只查 `new` / `rejected`”筛选
2. 当 `candidate_ids` 为空时：
   - 保持当前批处理行为不变

这样能避免运营显式点击“重新验证”时被异步任务层静默忽略。

## AI 能力变更

无。

本 issue 不新增 LLM 判断、AI 解释、AI 自动批准，也不让 AI 结果直接创建 `JobSource`。

## 权限与状态流转

### 1. 页面与接口权限

首版沿用现有开发态运营路由边界，不新增复杂鉴权逻辑；但接口语义上均视为 operator-only。

如果当前项目已有 `operator` 角色依赖注入，Step 3 应优先复用，而不是在候选来源接口上做单独特判。

### 2. 候选状态机收敛

首版执行状态流转如下：

```text
new -> validating
new -> rejected
validating -> pending_review
validating -> rejected
pending_review -> approved
pending_review -> rejected
pending_review -> validating
approved -> converted
approved -> rejected
rejected -> validating
```

与现有 `ISS-036` service 的差异：

1. 新增 `new -> rejected`
2. 新增 `pending_review -> validating`

原因：

1. 运营端确实需要拒绝未验证但明显无效的候选
2. 运营端确实需要对待审核候选发起重新验证

### 3. 转换动作状态规则

`convert-to-job-source` 的服务层规则：

1. `converted` 候选不可再次转换
2. `approved` 可直接转换
3. `pending_review` 可自动批准后再转换
4. `rejected`、`new`、`validating` 不可转换
5. 若已存在 `approved_job_source_id`，且与目标来源不同，则报错 `candidate_job_source_link_conflict`

## 错误处理

建议复用 `CandidateServiceError` 与 `JobServiceError`，并在 router 层转为统一 HTTP 错误。

新增或需要暴露的错误码：

1. `candidate_not_found`
2. `candidate_status_transition_not_allowed`
3. `candidate_conversion_requires_job_source`
4. `candidate_job_source_link_conflict`
5. `job_source_base_url_exists`
6. `candidate_rejection_reason_required`
7. `candidate_source_type_required`
8. `queue_unavailable`

错误策略：

1. 转换时若发现已有 `JobSource.base_url`，不视为错误，而是走绑定分支
2. 创建新 `JobSource` 时若 payload 缺少 `source_type`，返回 400
3. 重新验证入队失败时，保留当前页面与筛选条件，不清空表单

## 可观测性与审计

### 1. 审核日志

本 issue 需要把以下动作写入审核日志或现有等价审计表：

1. `approve`
2. `reject`
3. `revalidate_requested`
4. `convert_to_existing_job_source`
5. `convert_to_new_job_source`

日志最少字段：

1. `entity_type = "discovered_source_candidate"`
2. `entity_id = candidate.id`
3. `action`
4. `reason`
5. `metadata`
6. `actor_role = "operator"`

### 2. 任务追踪

重新验证动作返回的 `task_run_id` 应写入响应，并建议同步存入 `candidate_metadata.latest_task_run_id`，便于详情页追踪最近一次人工触发验证。

## 测试计划

### 1. 后端 service 测试

1. `new -> rejected` 合法
2. `pending_review -> validating` 合法
3. `pending_review -> approved -> converted` 合法
4. `pending_review` 直接转换时会先批准再转换
5. 转换时遇到已有 `JobSource.base_url` 会绑定已有来源，而不是重复创建
6. `converted` 候选再次转换失败
7. 缺少拒绝原因时拒绝失败

### 2. 后端 API 测试

1. `GET /dev/source-candidates` 可筛选、排序、分页
2. `GET /dev/source-candidates/{id}` 可返回候选详情与关联来源信息
3. `POST /approve` 成功
4. `POST /reject` 失败与成功路径
5. `POST /validate` 能返回 `task_id` / `task_run_id`
6. `POST /convert-to-job-source` 的“新建”与“绑定已有”两条路径

### 3. 前端测试

1. 候选来源列表页包含路由入口、筛选区域与操作按钮
2. 详情页包含验证摘要、样本职位、拒绝表单与转换表单
3. `converted` 状态下不再展示审核按钮
4. 空态与错误态文案存在

### 4. 手动验证路径

1. 进入 `/operator/job-sources`，确认可跳转到 `/operator/source-candidates`
2. 查看待审核候选列表
3. 打开某个候选详情页
4. 执行批准
5. 执行转正式来源
6. 跳转到 `/operator/job-sources/[sourceId]`，确认已关联
7. 对另一个候选执行拒绝并确认原因展示
8. 对待审核候选执行重新验证并确认返回任务信息

## 实现清单

1. 在 `backend/app/jobs/router.py` 新增候选来源 read/action schemas、serializers 和 endpoints。
2. 扩展 `DiscoveredSourceCandidateQuery` 与 `list_discovered_source_candidates()`，支持验证状态、置信分、排序与分页。
3. 在 `discovered_source_service.py` 扩展状态机，支持 `new -> rejected`、`pending_review -> validating`。
4. 新增候选批准/拒绝/转换的 service helper，封装“查已有 `JobSource` or 新建 `JobSource`”逻辑。
5. 复用 `create_job_source()`，确保新建正式来源默认 `inactive`。
6. 对 `source_validation.py` 做显式 `candidate_ids` 直通兼容。
7. 新增 `/operator/source-candidates` 与 `/operator/source-candidates/[candidateId]` 页面。
8. 在现有 `/operator/job-sources` 页补一个“候选来源审核”入口。
9. 补齐 backend API / service 测试与 frontend 页面测试。

## 剩余风险

1. `candidate_metadata` 当前是弱结构字段，详情页展示会依赖 `ISS-038` 的产物格式稳定性；Step 3 需要明确最小兼容 schema。
2. 当前仓库里中文页面文本存在编码痕迹，实施时需要避免在新页面继续放大乱码问题。
3. “重新验证”如果被频繁点击，可能造成重复入队；实现时应考虑最小防抖或在 `validating` 状态下禁用按钮。
4. 若后端目前尚未统一 operator 鉴权，本 issue 只能先维持开发态边界，正式权限收敛可能需要后续 foundation issue 承接。
