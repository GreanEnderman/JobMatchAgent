# ISS-013 Implementation Plan：实现运营端职位来源与异常职位页面

## 1. Issue 信息

- Issue ID: `ISS-013`
- 标题: 实现运营端职位来源与异常职位页面
- 设计输入:
  - `docs/issue-workflow/01-issue-briefs/ISS-013-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-013-technical-design.md`

## 2. 计划目标

在不新增推荐逻辑、不改数据库 schema、不引入正式认证体系的前提下，把现有职位来源配置页升级为可用的运营工作台，并补齐来源详情、异常职位列表、信息不完整职位列表和手动下架闭环，完成以下目标：

1. 运营首页可查看职位来源列表与最近采集结果摘要。
2. 运营可查看单个来源详情与最近原始职位结果。
3. 运营可查看异常职位列表。
4. 运营可查看信息不完整职位列表。
5. 运营可在页面中对职位执行手动下架，并在操作后看到状态刷新。
6. 全流程尽量复用 `JobSource`、`RawJob`、`Job API` 与现有状态维护接口。

## 3. 可能变更文件 / 模块

### 3.1 前端页面

1. `frontend/app/operator/job-sources/page.tsx`
2. `frontend/app/operator/job-sources/[sourceId]/page.tsx`
3. `frontend/app/operator/jobs/abnormal/page.tsx`
4. `frontend/app/operator/jobs/incomplete/page.tsx`

### 3.2 前端公共辅助

1. 视页面复杂度决定是否新增：
   - `frontend/app/operator/_lib/api.ts`
   - `frontend/app/operator/_lib/actions.ts`
   - `frontend/app/operator/_components/*`
2. 如引入最小 UI 组件，则可能新增：
   - `frontend/components/ui/button.tsx`
   - `frontend/components/ui/card.tsx`
   - `frontend/components/ui/table.tsx`
   - `frontend/components/ui/badge.tsx`

### 3.3 后端接口 / 查询

1. `backend/app/jobs/router.py`
2. `backend/app/jobs/raw_jobs.py` 或 `backend/app/jobs/job_queries.py`

### 3.4 测试

1. `frontend/tests/job-sources.test.mjs`
2. 新增 `frontend/tests/operator-job-ops.test.mjs`
3. `backend/tests/test_job_source_api.py`
4. `backend/tests/test_job_api.py`
5. `backend/tests/test_job_status_maintenance_api.py`

## 4. Build Order

按以下顺序实施，减少跨层返工：

1. 先补后端来源详情增强接口，锁定来源详情页所需数据结构。
2. 再实现前端运营页面骨架与数据读取。
3. 然后接入手动下架 server action 和页面刷新。
4. 最后补齐前后端测试与回归验证。

原因：

1. 运营页的主要不确定点在于“来源详情和最近采集结果”的后端响应形状。
2. 异常职位和信息不完整职位列表大部分可直接复用现有 `GET /dev/jobs`。
3. 手动下架依赖页面和后端契约都稳定后再接入，能减少 UI 与接口同时抖动。

## 5. 后端实施顺序

## 5.1 先新增来源详情增强接口

在 `backend/app/jobs/router.py` 中新增：

1. `JobSourceDetailResponse`
2. `GET /dev/job-sources/{source_id}/detail`

建议响应结构：

```text
JobSourceDetailResponse
- source: JobSourceResponse
- recent_raw_jobs: list[RawJobSummaryResponse]
- recent_raw_jobs_count: int
- latest_fetch_status: str | None
- latest_parse_status: str | None
```

实现要求：

1. `source` 复用现有 `get_job_source(session, source_id)`。
2. `recent_raw_jobs` 复用现有 `list_raw_jobs(session, source_id)`，只返回最近 N 条，建议 10 条。
3. `latest_fetch_status` 与 `latest_parse_status` 从最新一条 `RawJob` 推导。
4. 无 `RawJob` 时返回空数组和 `None`，不报错。

## 5.2 若现有 `list_raw_jobs()` 不支持排序/截断，补最小查询能力

优先策略：

1. 不改动 `RawJob` 数据模型。
2. 只在查询函数层补“按 `fetched_at desc` 排序并支持 limit”的能力。
3. 尽量不新增并行查询体系，优先在 `raw_jobs.py` 扩展现有函数。

## 5.3 不新增专用异常职位接口

异常职位与信息不完整职位继续复用：

1. `GET /dev/jobs?status=abnormal&only_active=false`
2. `GET /dev/jobs?quality_status=incomplete&only_active=false`

后端仅在以下情况下修改：

1. 若实现中发现筛选参数已存在但 API 测试覆盖不足，则补测试，不改接口设计。
2. 若发现 `only_active=false` 行为与设计不一致，再在 `job_queries.py` 层修正并补回归。

## 5.4 复用现有下架 / 恢复接口

不新增新的运营动作接口，直接复用：

1. `POST /dev/jobs/{job_id}/offline`
2. `POST /dev/jobs/{job_id}/restore`

本期重点是前端编排与页面刷新，不重写后端状态维护逻辑。

## 6. 前端实施顺序

## 6.1 先升级 `/operator/job-sources`

优先改造 `frontend/app/operator/job-sources/page.tsx`：

1. 保留现有来源配置表单与启停来源能力。
2. 在顶部增加运营工作台入口区：
   - “异常职位”
   - “信息不完整职位”
3. 在来源列表中增加“查看详情”入口。
4. 保留当前来源表格中的最近采集时间和最近错误摘要展示。

这一步的目标是把现有单页升级为运营首页，而不是立即追求组件抽象。

## 6.2 再实现来源详情页

新增 `frontend/app/operator/job-sources/[sourceId]/page.tsx`：

页面数据来源：

1. `GET /dev/job-sources/{source_id}/detail`

页面结构：

1. 来源概览卡
2. 最近采集状态卡
3. 最近原始职位结果表格

实现要求：

1. 对空数据场景给出明确 empty state。
2. 对失败场景给出错误提示，不让页面崩溃。

## 6.3 再实现异常职位页

新增 `frontend/app/operator/jobs/abnormal/page.tsx`：

页面数据来源：

1. `GET /dev/jobs?status=abnormal&only_active=false`

页面职责：

1. 展示异常职位列表。
2. 支持手动下架。
3. 可选支持恢复上线。

列表字段优先显示：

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

## 6.4 最后实现信息不完整职位页

新增 `frontend/app/operator/jobs/incomplete/page.tsx`：

页面数据来源：

1. `GET /dev/jobs?quality_status=incomplete&only_active=false`

页面结构尽量复用异常职位页，差异仅在：

1. 标题文案
2. 查询参数
3. 质量提示说明

## 7. 手动下架实施顺序

## 7.1 配置读取

前端统一读取运营用户配置：

1. `NEXT_PUBLIC_OPERATOR_USER_ID` 或服务端同等环境变量

实现要求：

1. 缺少该配置时，禁用“手动下架”按钮。
2. 页面显示“缺少运营账号配置”的提示，而不是静默失败。

## 7.2 Server Action

在运营页内部或 `_lib/actions.ts` 中封装：

1. `markJobOfflineAction`
2. 可选 `restoreJobOnlineAction`

调用方式：

1. `POST /dev/jobs/{job_id}/offline`
2. 请求体带：
   - `actor_user_id`
   - `actor_role: "operator"`
   - `reason: "manual_offline_from_operator_console"`

## 7.3 刷新策略

成功后按页面粒度刷新：

1. `revalidatePath("/operator/jobs/abnormal")`
2. `revalidatePath("/operator/jobs/incomplete")`
3. 视页面联动情况决定是否补：
   - `revalidatePath("/operator/job-sources")`

不引入全局客户端状态管理。

## 8. 组件与样式实施顺序

## 8.1 优先复用现有页面结构

因为仓库当前没有明显的 `frontend/components` 自建组件层，本期先按以下策略控制复杂度：

1. 优先复用现有 `job-sources/page.tsx` 的结构与 className 风格。
2. 只有当多个页面出现明显重复时，才抽出局部组件。

## 8.2 若需要引入 shadcn/ui，保持最小集合

仅在页面可读性明显受益时新增最少组件：

1. `button`
2. `card`
3. `table`
4. `badge`

约束：

1. 不新增 npm 依赖。
2. 不做全局设计系统迁移。
3. 不为了 shadcn/ui 而重写已可工作的页面。

## 9. 测试实施顺序

## 9.1 先补后端接口测试

### `backend/tests/test_job_source_api.py`

新增或补充：

1. `/dev/job-sources/{source_id}/detail` 返回来源基础信息。
2. 返回最近 `RawJob` 列表。
3. 无 `RawJob` 时返回空数组。
4. 不存在来源时返回 `404`。

### `backend/tests/test_job_api.py`

补充：

1. `status=abnormal&only_active=false` 返回异常职位。
2. `quality_status=incomplete&only_active=false` 返回信息不完整职位。

### `backend/tests/test_job_status_maintenance_api.py`

补充或确认：

1. 现有 `/dev/jobs/{job_id}/offline` 仍可正常调用。
2. 操作后返回状态为 `offline`。

## 9.2 再补前端静态测试

更新 `frontend/tests/job-sources.test.mjs`：

1. 断言首页新增运营入口文案。
2. 断言来源列表存在“查看详情”或等价入口。

新增 `frontend/tests/operator-job-ops.test.mjs`：

1. 断言异常职位页存在“异常职位”标题。
2. 断言信息不完整职位页存在“信息不完整职位”标题。
3. 断言来源详情页存在“最近采集状态”或等价文案。
4. 断言页面包含“手动下架”操作文案。

继续使用仓库当前的 Node 原生断言模式，不引入新测试库。

## 10. Manual Verification Path

实现完成后按以下顺序手工验证：

1. 打开 `/operator/job-sources`
   - 确认来源列表、最近采集时间、最近错误摘要可见。
   - 确认可进入“异常职位”“信息不完整职位”页。
2. 打开某个 `/operator/job-sources/{sourceId}`
   - 确认可看到来源概览、最近采集状态和最近原始职位结果。
3. 打开 `/operator/jobs/abnormal`
   - 确认页面只拉取并展示异常职位。
   - 点击“手动下架”后，职位状态刷新为 `offline`。
4. 打开 `/operator/jobs/incomplete`
   - 确认页面只拉取并展示 `quality_status=incomplete` 职位。
   - 点击“手动下架”后，职位状态刷新为 `offline`。

## 11. 自动验证命令

后端：

```text
cd backend
python -m pytest tests/test_job_source_api.py tests/test_job_api.py tests/test_job_status_maintenance_api.py
python -m ruff check .
python -m mypy app
```

前端：

```text
cd frontend
npm test
npm run lint
npm run typecheck
```

如果某条命令因仓库现状失败，需要如实记录，不跳过可运行部分。

## 12. 风险与约束

1. 当前仓库没有明显的现成 shadcn/ui 组件目录，若强行完整引入可能扩大 scope；应优先保证页面可用与可验收。
2. `actor_user_id` 依赖环境变量配置，这是 dev/operator 过渡方案；缺少配置时必须有显式降级行为。
3. 来源详情页若直接展示 `RawJob` 摘要，信息量已经足够支撑首期“最近采集结果”，不要把范围扩展成任务运行历史中心。
4. 异常职位页只覆盖 `status=abnormal`，不要在实现时私自混入 `pending_review` 或其他运营池。
5. 手动下架是主验收目标；恢复上线仅作为低成本兼容项，若实现中扩大风险，可延后但要提前在执行阶段明确。

## 13. 完成定义

满足以下条件即可视为 `ISS-013` 可进入编码实施：

1. 来源详情增强接口的数据结构与页面用途已明确。
2. 前端四个运营页面的文件范围与职责边界已清晰。
3. 异常职位、信息不完整职位、手动下架三条主流程都有明确的接口映射。
4. 后端、前端、手工验证命令均已列出。
5. 编码时可以按“后端详情接口 -> 运营首页 -> 来源详情页 -> 两个职位列表页 -> 动作接入 -> 测试验证”的顺序直接实施，而无需补新的架构决策。
