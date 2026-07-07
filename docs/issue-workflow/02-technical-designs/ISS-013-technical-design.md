# ISS-013 Technical Design：实现运营端职位来源与异常职位页面

## 已批准范围摘要

基于已批准的 Step 1 brief，`ISS-013` 目标是在现有职位来源配置、职位库查询和职位状态维护能力之上，交付一个可供运营直接使用的页面入口，覆盖以下能力：

1. 职位来源列表。
2. 来源详情和最近采集状态查看。
3. 异常职位列表。
4. 信息不完整职位列表。
5. 职位手动下架，并在操作后正确刷新状态。

本期明确复用：

1. `ISS-004` 的 `JobSource` 配置与 `/dev/job-sources` 基础接口。
2. `ISS-011` 的 `/dev/jobs/{job_id}/offline` 与 `/dev/jobs/{job_id}/restore` 状态维护边界。
3. `ISS-012` 的 `/dev/jobs`、`/dev/jobs/{job_id}`、`source_summary`、分页与筛选能力。

本期不承载：

1. 推荐逻辑。
2. 学生侧职位展示。
3. 新的质量判定规则。
4. 批量上下架、复杂搜索、导出、审核工作流。

## 影响模块

前端模块：

1. `frontend/app/operator/job-sources/page.tsx`
2. `frontend/app/operator/job-sources/[sourceId]/page.tsx`（新增）
3. `frontend/app/operator/jobs/abnormal/page.tsx`（新增）
4. `frontend/app/operator/jobs/incomplete/page.tsx`（新增）
5. `frontend/tests/job-sources.test.mjs`
6. 视实现情况新增运营页测试文件，例如 `frontend/tests/operator-job-ops.test.mjs`

后端模块：

1. `backend/app/jobs/router.py`
2. `backend/app/jobs/job_queries.py`
3. `backend/app/jobs/raw_jobs.py`（仅在需要来源详情的最近采集结果增强时增补查询）

测试模块：

1. `backend/tests/test_job_api.py`
2. `backend/tests/test_job_source_api.py`
3. `backend/tests/test_job_status_maintenance_api.py`
4. 如有新增接口，则补充对应 API 测试

## 设计决策总览

### 1. 页面 IA 决策

本期不把所有能力硬塞进现有单页，而是采用“一个来源入口页 + 三个聚焦子页面”的运营信息架构：

1. `/operator/job-sources`
   - 作为运营首页和来源列表页。
   - 展示来源列表、最近采集结果摘要，并给出异常职位/信息不完整职位入口。
2. `/operator/job-sources/[sourceId]`
   - 作为来源详情页。
   - 展示来源基础信息、最近采集状态和来源相关的最近原始职位摘要。
3. `/operator/jobs/abnormal`
   - 展示异常职位列表，支持进入详情和手动下架。
4. `/operator/jobs/incomplete`
   - 展示信息不完整职位列表，支持进入详情和手动下架。

选择该方案的原因：

1. 当前仓库只有一个 `frontend/app/operator/job-sources/page.tsx`，继续把全部运营台能力堆到同页会让页面职责过重。
2. Next.js App Router 用多页面拆分更贴近现有目录模式，也更利于后续增加“待审核职位”“企业岗位审核”等运营页。
3. “来源详情”和“异常职位处理”是两种不同任务流，拆页比折叠区/抽屉更清晰，也更易测试。

### 2. 手动上下架范围决策

本期页面主验收只保证“手动下架”，但保留“恢复上线”按钮的接口编排能力作为低成本兼容项。

处理方式：

1. 异常职位页与信息不完整职位页默认暴露“手动下架”操作。
2. 若列表中出现 `status=offline` 的职位，可在设计中允许展示“恢复上线”按钮，但不把它作为首期主验收路径。
3. 首页和来源详情页不承担批量状态治理，只承担导航与查看。

这样做的原因：

1. 需求范围提到“手动上下架”，但验收标准只明确验证“手动下架”。
2. 保留恢复入口几乎不增加后端成本，因为 `/dev/jobs/{job_id}/restore` 已存在。
3. 将主验证聚焦在“下架后状态正确更新”能让 implementation scope 更稳。

## 数据模型变更

本 issue 默认不新增数据库 schema，也不新增 migration。

理由：

1. 来源列表已由 `JobSource` 提供 `name`、`source_type`、`status`、`last_run_at`、`last_error` 等字段。
2. 职位列表已由 `Job` 提供 `status`、`quality_status`、`source_summary`、`company_name` 等字段。
3. 手动下架与恢复逻辑已由 `ISS-011` 落在 `Job.status` 与相关审计记录上。

仅允许做“查询与响应层”增补，不做表结构扩展。

## API 设计

## 1. 直接复用的现有接口

以下接口不需要重做，可直接成为运营页数据来源：

1. `GET /dev/job-sources`
   - 用于来源列表页。
2. `GET /dev/job-sources/{source_id}`
   - 用于来源详情基础信息。
3. `GET /dev/jobs`
   - 用于异常职位和信息不完整职位列表。
4. `GET /dev/jobs/{job_id}`
   - 用于职位详情弹层、详情跳转或操作后刷新。
5. `POST /dev/jobs/{job_id}/offline`
   - 用于手动下架。
6. `POST /dev/jobs/{job_id}/restore`
   - 作为可选恢复入口。

## 2. 本期建议新增的最小接口

为了让“来源详情和采集状态”真正可用，本期建议新增一个来源详情增强接口，而不是让前端拼多个接口：

### 2.1 `GET /dev/job-sources/{source_id}/detail`

用途：

1. 一次性返回来源基础信息。
2. 返回最近采集状态摘要。
3. 返回与该来源关联的最近 `RawJob` 列表摘要，作为“最近采集结果”的最小承载。

建议响应结构：

```text
JobSourceDetailResponse
- source: JobSourceResponse
- recent_raw_jobs: list[RawJobSummaryResponse]
- recent_raw_jobs_count: int
- latest_fetch_status: str | None
- latest_parse_status: str | None
```

字段说明：

1. `source`
   - 直接复用现有 `JobSourceResponse`。
2. `recent_raw_jobs`
   - 从 `list_raw_jobs(session, source_id)` 截取最近 N 条，例如 10 条。
3. `recent_raw_jobs_count`
   - 表示该来源当前可追溯的 `RawJob` 数量。
4. `latest_fetch_status`
   - 从最新一条 `RawJob` 推导；若没有记录则为 `None`。
5. `latest_parse_status`
   - 从最新一条 `RawJob` 推导；若没有记录则为 `None`。

为何不直接让前端串 `GET /dev/job-sources/{id}` + `GET /dev/raw-jobs?source_id=...`：

1. 运营页需要的是“来源详情视图”，不是两个独立资源的自由拼接。
2. 一次性响应更利于页面渲染和测试。
3. 可将“最近采集结果”的首期定义收敛在后端，避免前端自行推导“最新状态”。

## 3. 异常职位与信息不完整职位的查询策略

不新增专门的 `/operator/*` 后端接口，继续复用 `GET /dev/jobs` 的筛选能力。

### 3.1 异常职位页

调用方式：

```text
GET /dev/jobs?status=abnormal&only_active=false&limit=20&offset=0
```

说明：

1. `status=abnormal` 明确覆盖异常职位。
2. `only_active=false` 避免默认仅看 `recruiting` / `closing_soon`。
3. 首期不额外混入 `pending_review`，避免把“异常”与“待审核”语义混淆。

### 3.2 信息不完整职位页

调用方式：

```text
GET /dev/jobs?quality_status=incomplete&only_active=false&limit=20&offset=0
```

说明：

1. “信息不完整”以既有 `quality_status=incomplete` 为准。
2. `only_active=false` 允许运营查看已被下架或已关闭的历史问题职位，避免因为默认过滤丢失排查上下文。

### 3.3 列表字段最小集

两类列表都复用 `JobSummaryResponse`，前端重点展示：

1. `title`
2. `company_name`
3. `city`
4. `job_category`
5. `job_type`
6. `status`
7. `quality_status`
8. `deadline`
9. `source_type`
10. `updated_at`

不要求在列表页展示完整 JD 或复杂来源链路；需要更多信息时进入职位详情。

## 4. 手动下架操作设计

### 4.1 前端请求

运营页中的“手动下架”按钮调用：

```text
POST /dev/jobs/{job_id}/offline
```

请求体继续复用现有结构：

```json
{
  "actor_user_id": "<operator-user-id>",
  "actor_role": "operator",
  "reason": "manual_offline_from_operator_console"
}
```

### 4.2 `actor_user_id` 策略

由于当前仓库尚未接入正式运营登录态，本期沿用 dev/operator 风格，采用“页面内固定 dev operator id 配置”的方式完成操作编排。

建议：

1. 前端从 `NEXT_PUBLIC_OPERATOR_USER_ID` 或服务端 `OPERATOR_USER_ID` 环境变量读取。
2. 若未配置，则页面禁用上下架按钮并显示配置提示。

不在本期新做账号选择器或 operator session 注入。

### 4.3 操作后刷新策略

前端使用 Next.js server action + `revalidatePath()` 处理：

1. 在异常职位页和信息不完整职位页的 action 中提交 API 请求。
2. 成功后 `revalidatePath("/operator/jobs/abnormal")` 或 `revalidatePath("/operator/jobs/incomplete")`。
3. 若有来源详情页或来源列表页也展示相关状态摘要，可按需补充 `revalidatePath("/operator/job-sources")`。

这样可以满足“操作后状态正确更新”的验收闭环，而不引入客户端状态管理库。

## 前端设计

## 1. 页面结构

### 1.1 `/operator/job-sources`

职责：

1. 展示来源列表。
2. 展示最近采集结果摘要。
3. 提供跳转到来源详情、异常职位页、信息不完整职位页的入口。

页面区域：

1. 顶部 Hero
   - 页面标题、运营说明、三个导航入口按钮。
2. 来源列表表格
   - 复用当前页面的来源基础表格。
   - 新增“详情”链接。
   - 保留现有新增/编辑/启停来源表单。
3. 质量治理入口卡片
   - “异常职位”
   - “信息不完整职位”

### 1.2 `/operator/job-sources/[sourceId]`

职责：

1. 展示单个来源的基础信息。
2. 展示最近采集状态。
3. 展示最近原始职位结果摘要，帮助运营判断该来源是否持续产出异常数据。

页面区域：

1. 来源概览卡
   - `name`
   - `source_type`
   - `base_url`
   - `status`
   - `priority`
   - `crawl_frequency`
2. 最近采集状态卡
   - `last_run_at`
   - `last_error`
   - `latest_fetch_status`
   - `latest_parse_status`
3. 最近原始职位表格
   - `raw_title`
   - `raw_company`
   - `raw_location`
   - `fetch_status`
   - `parse_status`
   - `fetched_at`

### 1.3 `/operator/jobs/abnormal`

职责：

1. 展示异常职位。
2. 支持手动下架。
3. 支持跳转回来源或职位详情。

页面区域：

1. 筛选说明区
   - 明确该页展示 `status=abnormal`。
2. 职位表格
   - 列表字段见上。
3. 行内操作
   - “查看详情”
   - “手动下架”
   - 若职位已下架，可选展示“恢复上线”

### 1.4 `/operator/jobs/incomplete`

职责：

1. 展示信息不完整职位。
2. 支持手动下架。
3. 帮助运营识别质量问题而非推荐问题。

页面区域与异常职位页保持一致，只是筛选语义改为 `quality_status=incomplete`。

## 2. shadcn/ui 使用策略

仓库当前未看到独立 `frontend/components` 目录或现成 shadcn/ui 组件目录，因此本期设计按“最小引入、局部落地”处理：

1. 若仓库已有 shadcn/ui 基础但未集中在 `components`，优先复用已有样式模式。
2. 若仓库尚未正式落 shadcn/ui 组件文件，则本期在 `frontend/components/ui` 下引入最少量组件：
   - `button`
   - `card`
   - `table`
   - `badge`
   - `input`
   - `select`
3. 不额外引入新依赖，只在现有前端依赖允许范围内实现。

实现原则：

1. 页面风格与现有 `operator/job-sources` 一致，不做全站主题重构。
2. 运营页优先突出信息密度和状态可读性，而不是花哨交互。

## 异步任务变更

本期不新增异步任务。

关系说明：

1. 来源详情页读取已存在的 `JobSource` 与 `RawJob` 数据，不触发补采集。
2. 若保留“立即采集”入口，可直接复用现有 `POST /dev/job-sources/{source_id}/crawl`，但它不是本期必需验收项。
3. 本期不做“页面点击后自动刷新抓取任务状态”的轮询能力。

## AI 能力变更

本期无新增 AI 能力。

页面只消费已存在的数据质量与职位状态字段：

1. `Job.status`
2. `Job.quality_status`
3. `RawJob.fetch_status`
4. `RawJob.parse_status`

## 权限与状态流转

## 1. 权限边界

本期继续采用 dev/operator 边界，不接入正式认证。

约定：

1. `/operator/*` 页面是运营界面。
2. 页面中的写操作统一携带 `actor_role="operator"`。
3. `actor_user_id` 来自配置的 dev operator 用户。

后续若接入正式登录：

1. 页面本身保留。
2. server action 从 session 中取真实 operator 用户 ID 即可，无需改动页面信息架构。

## 2. 状态流转

### 2.1 异常职位页

1. 初始状态：`status=abnormal`
2. 手动下架后：`status=offline`
3. 若启用恢复入口：`offline -> recruiting / closing_soon / pending_review` 的具体回流规则继续由 `ISS-011` 服务控制

### 2.2 信息不完整职位页

1. `quality_status=incomplete` 不一定意味着 `status=abnormal`
2. 运营可对其执行手动下架，使其从“可投递但质量差”转为“人工下架”
3. 页面不负责修正文案内容或重新清洗，只负责状态治理

## 错误处理

前端错误处理策略：

1. 来源列表或详情拉取失败时，展示空态或错误提示卡，不让页面崩溃。
2. 手动下架失败时，在当前页展示错误消息，并保持原列表不变。
3. 如果 `OPERATOR_USER_ID` 未配置，按钮禁用并提示“缺少运营账号配置”。

后端错误处理策略：

1. 复用现有 `_status_for_error()` 行为。
2. 若新增 `/dev/job-sources/{source_id}/detail`，来源不存在时返回 `404 source_not_found`。
3. 最近原始职位为空不视为错误，返回空数组和空状态字段。

## 可观测性与审计

本期不新增独立审计表。

复用已有机制：

1. 手动下架/恢复动作沿用 `ISS-011` 的状态维护审计链路。
2. 来源采集结果直接读取 `JobSource.last_run_at`、`JobSource.last_error` 和 `RawJob` 状态，不另建页面访问日志。

## 测试计划

## 1. 后端测试

### 1.1 若新增来源详情接口

补充 `backend/tests/test_job_source_api.py`：

1. `/dev/job-sources/{source_id}/detail` 返回 `source`。
2. 返回 `recent_raw_jobs`。
3. 无 `RawJob` 时返回空数组与空状态。
4. 不存在来源时返回 `404`。

### 1.2 复用现有职位接口测试

补充 `backend/tests/test_job_api.py`：

1. `status=abnormal&only_active=false` 可正确返回异常职位。
2. `quality_status=incomplete&only_active=false` 可正确返回信息不完整职位。
3. 手动下架后再次查询，职位状态变为 `offline`。

## 2. 前端测试

补充或更新前端静态测试：

1. `frontend/tests/job-sources.test.mjs`
   - 断言首页存在来源列表与运营入口文案。
2. 新增 `frontend/tests/operator-job-ops.test.mjs`
   - 断言异常职位页、信息不完整职位页和来源详情页包含关键标题与表格结构。

如仓库已有更完整的前端测试方式，可升级为页面渲染级测试；本期至少保留源码结构断言。

## 3. 手工验证路径

1. 打开 `/operator/job-sources`
   - 确认可看到来源列表、最近采集时间、最近错误摘要。
   - 确认能进入“异常职位”“信息不完整职位”页。
2. 打开 `/operator/job-sources/{sourceId}`
   - 确认可看到来源详情和最近原始职位摘要。
3. 打开 `/operator/jobs/abnormal`
   - 确认仅展示异常职位。
   - 点击“手动下架”后，列表或详情中的状态更新为 `offline`。
4. 打开 `/operator/jobs/incomplete`
   - 确认仅展示 `quality_status=incomplete` 的职位。
   - 点击“手动下架”后，状态更新正确。

## 实现清单

1. 扩展 `frontend/app/operator/job-sources/page.tsx`，把现有来源配置页升级为运营入口页。
2. 新增 `frontend/app/operator/job-sources/[sourceId]/page.tsx` 来源详情页。
3. 新增 `frontend/app/operator/jobs/abnormal/page.tsx`。
4. 新增 `frontend/app/operator/jobs/incomplete/page.tsx`。
5. 为职位下架与恢复实现 server action 和 `revalidatePath()` 刷新。
6. 视需要新增 `GET /dev/job-sources/{source_id}/detail`。
7. 补齐后端与前端测试。

## 剩余风险

1. 仓库当前看不到现成的 shadcn/ui 组件目录，实际编码时可能需要先以最小方式补组件文件或使用现有 HTML 结构过渡；这需要在 Step 3 明确文件清单。
2. 正式 operator 登录态尚未存在，因此 `actor_user_id` 配置方案是临时开发态约定，后续需要独立 issue 收口为真实会话用户。
3. “来源详情”的最近采集结果首期以 `RawJob` 摘要承载，不能替代完整任务运行历史；若未来要展示任务级失败原因，需要额外 issue 扩展 `TaskRun` 查询。
4. 异常职位页当前只覆盖 `status=abnormal`，不自动混入 `pending_review`；如果产品后续把两者视为同一运营池，需要再做语义调整。
