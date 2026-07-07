# ISS-039 候选来源审核与转正式来源 Implementation Plan

## 实施目标

在不扩大 `ISS-039` 范围的前提下，补齐候选来源审核闭环：

1. 后端提供候选来源列表、详情、批准、拒绝、重新验证、转正式来源 API。
2. 前端新增候选来源列表页和详情页，并接入现有运营入口。
3. 转换动作复用现有 `JobSource` 服务边界，保证 `base_url` 幂等绑定，不重复创建正式来源。
4. 用后端与前端测试锁住首版审核路径。

## 可能变更的文件与模块

### 后端

1. `backend/app/jobs/router.py`
2. `backend/app/jobs/discovered_source_service.py`
3. `backend/app/jobs/service.py`
4. `backend/app/models/enums.py`
5. `backend/app/models/jobs.py`
6. 审核日志相关模块，例如 `backend/app/models/observability.py`、对应 service/helper
7. 新增候选来源 API 测试文件
8. `backend/tests/test_discovered_source_service.py`
9. 如有需要，补充 `backend/tests/test_source_validation_service.py`

### 前端

1. `frontend/app/operator/job-sources/page.tsx`
2. 新增 `frontend/app/operator/source-candidates/page.tsx`
3. 新增 `frontend/app/operator/source-candidates/[candidateId]/page.tsx`
4. `frontend/tests/job-sources.test.mjs`
5. `frontend/tests/operator-job-ops.test.mjs`
6. 新增候选来源页面测试文件

## 实施顺序

### 1. 后端先补 service 边界

先修改 `backend/app/jobs/discovered_source_service.py`，把候选状态机和审核动作边界收敛好，再让 router 与前端消费这些能力。

具体任务：

1. 扩展 `ALLOWED_STATUS_TRANSITIONS`
   - 支持 `new -> rejected`
   - 支持 `pending_review -> validating`
2. 扩展 `DiscoveredSourceCandidateQuery`
   - 新增 `validation_status`
   - 新增 `min_confidence_score`
   - 新增 `max_confidence_score`
   - 新增排序字段
   - 如实现分页，也新增 `limit` / `offset`
3. 扩展 `list_discovered_source_candidates()`
   - 支持新增过滤与排序
4. 新增审核动作 helper
   - `approve_discovered_source_candidate(...)`
   - `reject_discovered_source_candidate(...)`
   - `convert_discovered_source_candidate_to_job_source(...)`
5. 在转换 helper 中封装两条路径
   - 命中已有 `JobSource.base_url` 时绑定已有来源
   - 未命中时创建新的 `JobSource`

原因：

1. 审核和转换动作不能散落在 router 里，否则后续测试会难以收敛。
2. `convert-to-job-source` 需要同时理解 candidate 状态机和 `JobSource` 去重规则，最适合放在 service 层集中实现。

### 2. 调整 `JobSource` 创建策略

`backend/app/jobs/service.py` 当前 `create_job_source()` 会把新来源默认创建成 `SourceStatus.ACTIVE`。本 issue 需要避免候选一经转换立即进入活跃抓取状态。

处理顺序：

1. 为 `JobSourceInput` 增加可选 `status`
2. 或新增专用 helper，例如 `create_inactive_job_source_from_candidate(...)`
3. 保持现有 `/dev/job-sources` 手工创建来源路径行为不被意外改变

推荐做法：

1. 保持 `create_job_source()` 默认行为兼容旧入口
2. 在候选转换 helper 中显式传入 `SourceStatus.INACTIVE`

这样影响面更小，也更容易 review。

### 3. 后端再补 router API

在 `backend/app/jobs/router.py` 中新增候选来源相关 schema、serializer 与 endpoint。

建议按这个顺序落地：

1. 定义列表响应 schema
2. 定义详情响应 schema
3. 定义 `RejectCandidateRequest`
4. 定义 `ConvertCandidateRequest`
5. 定义 `CandidateActionResponse` 或 `CandidateConversionResponse`
6. 新增 `GET /dev/source-candidates`
7. 新增 `GET /dev/source-candidates/{candidate_id}`
8. 新增 `POST /dev/source-candidates/{candidate_id}/approve`
9. 新增 `POST /dev/source-candidates/{candidate_id}/reject`
10. 新增 `POST /dev/source-candidates/{candidate_id}/validate`
11. 新增 `POST /dev/source-candidates/{candidate_id}/convert-to-job-source`

实现约束：

1. 重新验证接口直接复用 `enqueue_source_validation_run()`，并传入单个 `candidate_id`
2. 明确把后端错误码原样保留在 `detail`
3. `convert-to-job-source` 需要在响应中回传 `job_source.id` 与是否新建

### 4. 审计与可观测性在后端动作稳定后接入

如果当前仓库已有统一审核日志写入 helper，就在 approve/reject/convert/revalidate 四类动作中补齐；如果还没有现成 helper，就至少先在实现计划阶段把日志写入封装在单一函数里，避免直接散写。

首版最小要求：

1. 批准写一条日志
2. 拒绝写一条日志
3. 重新验证请求写一条日志或任务事件
4. 转换写一条日志，区分
   - 绑定已有 `JobSource`
   - 新建 `JobSource`

### 5. 前端列表页实现

等后端列表 API 结构稳定后，再实现 `/operator/source-candidates`。

构建顺序：

1. 先实现 `fetchSourceCandidates(searchParams)` 读取
2. 再实现筛选表单
3. 再实现表格与状态 pill
4. 最后接 server action
   - `approveCandidateAction`
   - `revalidateCandidateAction`

首版注意点：

1. 拒绝与转换留到详情页，减少列表页复杂度
2. 复用 `job-sources` 页样式类名，避免新增大量样式
3. 保持 `cache: "no-store"`，和现有运营页面一致

### 6. 前端详情页实现

在 `/operator/source-candidates/[candidateId]` 中完成完整审核动作。

推荐顺序：

1. 先实现 `fetchSourceCandidateDetail(candidateId)`
2. 再实现基础信息与验证摘要
3. 再实现样本职位表
4. 再实现已关联正式来源区块
5. 最后接三个 server action
   - `rejectCandidateAction`
   - `revalidateCandidateAction`
   - `convertCandidateAction`

关键交互约束：

1. `validating` 状态下禁用审核操作
2. `converted` 状态下仅展示关联结果，不再展示转换表单
3. `pending_review` 与 `approved` 都允许显示转换表单
4. 拒绝动作必须要求 `reason`

### 7. 运营入口补链

最后修改 `frontend/app/operator/job-sources/page.tsx`，在现有“运营入口”卡片中新增候选来源审核跳转。

这样做的原因是：

1. 这是最小改动
2. 不会和候选来源页面开发相互阻塞
3. 测试点清晰

## 数据与迁移顺序

本 issue 原则上不新增 migration。

执行顺序：

1. 先确认 `ISS-036` 已有 `DiscoveredSourceCandidate` 所需字段全部满足 Step 2 设计
2. 若实现时发现缺字段，优先评估是否可以从 `candidate_metadata` 读取
3. 只有在无法满足列表/详情/转换闭环时才新增 schema 变更

当前根据代码阅读，首版预计无需数据迁移。

## API 实现顺序

1. `GET /dev/source-candidates`
2. `GET /dev/source-candidates/{candidate_id}`
3. `POST /dev/source-candidates/{candidate_id}/approve`
4. `POST /dev/source-candidates/{candidate_id}/reject`
5. `POST /dev/source-candidates/{candidate_id}/validate`
6. `POST /dev/source-candidates/{candidate_id}/convert-to-job-source`

原因：

1. 前端页面开发依赖读取接口先稳定
2. 审核动作比转换动作简单，适合作为先行收敛接口
3. 转换动作跨 candidate 与 `JobSource` 两个域，放最后实现更稳

## 前端实现顺序

1. 先加 `/operator/job-sources` 入口链接
2. 再做候选来源列表页
3. 再做候选来源详情页
4. 最后补按钮状态、错误文案和跳转体验

## 测试实现顺序

### 1. 后端测试

先写或扩展 service 测试，再写 API 测试。

原因：

1. service 测试更容易精确锁住状态机与转换逻辑
2. API 测试更适合验证 HTTP 契约、入参校验与响应序列化

新增/更新测试点：

1. `backend/tests/test_discovered_source_service.py`
   - `new -> rejected`
   - `pending_review -> validating`
   - `approve`
   - `convert with existing source`
   - `convert with new inactive source`
2. 新增 `backend/tests/test_discovered_source_candidate_api.py`
   - 列表接口
   - 详情接口
   - 批准接口
   - 拒绝接口
   - 重新验证接口
   - 转换接口
3. 如需要，补 `backend/tests/test_source_validation_service.py`
   - 显式 `candidate_ids` 路径对 `pending_review` 候选仍可入队并执行

说明：

根据当前代码，`source_validation.py` 在 `candidate_ids` 非空时已经直接按 ID 加载候选，不会被默认 `new/rejected` 批量筛选逻辑拦住。因此这里主要是补测试防回归，而不是做核心逻辑重构。

### 2. 前端测试

新增或更新：

1. `frontend/tests/job-sources.test.mjs`
   - 新增候选来源审核入口断言
2. `frontend/tests/operator-job-ops.test.mjs`
   - 保持既有来源详情断言不回归
3. 新增 `frontend/tests/source-candidates.test.mjs`
   - 列表页关键文案
   - 详情页关键文案
   - 转换表单字段
   - 拒绝原因字段

## 手动验证路径

### 后端手动验证

1. 启动后端
2. 调用 `GET /dev/source-candidates`
3. 调用 `GET /dev/source-candidates/{candidate_id}`
4. 调用 `POST /approve`
5. 调用 `POST /reject`
6. 调用 `POST /validate`
7. 调用 `POST /convert-to-job-source`
8. 确认已有 `base_url` 时不会重复创建 `JobSource`

### 前端手动验证

1. 打开 `/operator/job-sources`
2. 点击“候选来源审核”
3. 在 `/operator/source-candidates` 看到列表与筛选
4. 进入某个详情页
5. 执行拒绝并确认原因保留
6. 执行重新验证并确认页面反馈
7. 执行转正式来源
8. 查看 `/operator/job-sources/[sourceId]` 或详情页关联结果

## 风险与控制

1. `candidate_metadata` 结构可能与设计文档里的命名略有差异。
控制方式：实现时先兼容当前 `source_validation.py` 已写入的 `metadata["validation"]` 结构，再按需做向后兼容映射。

2. 现有 `create_job_source()` 默认创建 active 来源，容易误把新转换来源直接加入抓取池。
控制方式：把“候选转换新建来源”封装成单独路径，并明确传入 `inactive`。

3. 当前前端页面存在中文编码痕迹，新增页面如果直接复制粘贴可能继续放大问题。
控制方式：实现时优先沿用 ASCII 代码结构，中文文案只在必要位置新增，并确保文件编码一致。

4. 审计日志落点若不统一，后续维护会分散。
控制方式：即使首版日志能力有限，也先把日志写入收口到一个 helper。

## 建议的提交内部分段

如果实现阶段要拆成可 review 的逻辑块，推荐按下面顺序推进：

1. 后端 service 与状态机
2. 后端 router 与 API 测试
3. 前端列表页与入口
4. 前端详情页与动作
5. 联调与收尾测试
