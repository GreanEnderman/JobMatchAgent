# ISS-004 Technical Design：实现职位来源配置管理

## 1. Issue 信息

- Issue ID：`ISS-004`
- 标题：实现职位来源配置管理
- 类型：Standard business feature / data pipeline support
- 依赖：`ISS-002`、`ISS-003`
- 已批准范围：`docs/issue-workflow/01-issue-briefs/ISS-004-brief.md`

## 2. 已批准范围摘要

本 issue 需要把已经存在的 `JobSource` 数据模型落地为可操作的运营能力，覆盖三块：

1. 后端 `JobSource` CRUD API。
2. 前端运营来源列表页与来源表单。
3. 为后续采集任务提供“仅读取启用来源”的稳定服务入口，并通过测试锁定该行为。

本 issue 不实现真实采集任务、调度器、异常职位处理台或复杂来源规则配置；这些能力分别归属 `ISS-005`、`ISS-011`、`ISS-013` 等后续 issue。

## 3. 受影响模块

后端：

- `backend/app/main.py`
- `backend/app/models/enums.py`
- `backend/app/models/jobs.py`
- `backend/app/jobs/service.py`
- `backend/app/jobs/router.py`
- `backend/tests/test_dev_account_api.py`
- 新增 `backend/tests/test_job_source_api.py`
- 新增 `backend/tests/test_job_source_services.py`

前端：

- `frontend/app/`
- 新增 `frontend/app/operator/job-sources/page.tsx`
- 新增 `frontend/app/operator/job-sources/actions.ts` 或同等 server/client 交互文件
- 新增 `frontend/tests/job-sources.test.mjs`

说明：

1. 当前仓库没有独立 `job_sources` 模块，且 `JobSource` 与 `RawJob`、`Job` 已归属 `jobs` 边界。
2. 本 issue 延续现有最小骨架方式，先在 `jobs` 边界内补齐来源管理，不为了模块纯度新增一整套后台架构。

## 4. 设计原则

1. 复用现有 `JobSource` 模型和 `jobs` 模块，优先补 service / router / tests。
2. API 先沿用现有 `/dev/...` 风格的开发态入口，与 `ISS-003` 的轻量账号与学校入口保持一致。
3. 在模型层保留兼容性，在 API 输入层收敛首期允许的来源类型。
4. 通过服务函数而不是口头约定落实“停用来源不参与采集读取”。
5. 前端优先实现单页运营能力，不提前搭建完整后台导航系统。

## 5. 数据模型变化

## 5.1 现状复用

现有 `backend/app/models/jobs.py` 已有 `JobSource`：

- `name`
- `source_type`
- `base_url`
- `priority`
- `crawl_frequency`
- `status`
- `last_run_at`
- `last_error`
- `metadata`

这组字段已经覆盖本 issue 的核心要求，因此本 issue 默认不新增 migration，不调整表结构。

## 5.2 枚举策略

现有 `JobSourceType` 包含：

- `company_careers`
- `school_job_board`
- `college_job_board`
- `enterprise_public_page`
- `job_site_public_page`
- `api`
- `enterprise_direct`

本 issue 首期允许运营配置的写入范围仅限：

- `company_careers`
- `school_job_board`
- `college_job_board`
- `enterprise_public_page`
- `job_site_public_page`
- `api`

设计决策：

1. 不在本 issue 修改数据库枚举或 ORM 枚举，避免引入不必要 migration 风险。
2. 在 API schema / service 校验层限制允许写入的来源类型。
3. 若数据库里未来存在 `enterprise_direct` 记录，列表 API 可以读出，但前端创建 / 编辑表单不提供该选项。

这样可兼容已有模型，同时严格遵守本期业务范围。

## 5.3 状态字段解释

复用现有 `SourceStatus`：

- `active`
- `inactive`
- `failed`

本 issue 对三者的语义约束：

1. `active`：采集候选来源，可被后续采集读取服务返回。
2. `inactive`：人工停用，不允许被采集读取服务返回。
3. `failed`：最近一次采集失败后的状态保留值，本 issue 不要求自动写入，但 API / UI 需要可展示。

补充说明：

1. “启用 / 停用”在 UI 语义上对应 `active` 与 `inactive`。
2. `failed` 保持为兼容性状态，服务层在“可采集来源”查询中同样排除。

## 6. API 设计

## 6.1 路由归属

沿用现有开发态入口风格，在 `backend/app/jobs/router.py` 中补充 `JobSource` 相关路由：

- `GET /dev/job-sources`
- `POST /dev/job-sources`
- `GET /dev/job-sources/{source_id}`
- `PATCH /dev/job-sources/{source_id}`
- `POST /dev/job-sources/{source_id}/activate`
- `POST /dev/job-sources/{source_id}/deactivate`

原因：

1. 现有工程还没有正式运营鉴权框架。
2. `ISS-003` 已证明 dev 风格路由适合作为 MVP 过渡方案。
3. 后续若切换到正式运营 API，可在 `ISS-013` 或独立重构 issue 中平移。

## 6.2 请求与响应 Schema

### 创建请求 `JobSourceCreate`

字段：

- `name: str`
- `source_type: str`
- `base_url: str`
- `priority: int`
- `crawl_frequency: str | None`

规则：

1. `name` 非空。
2. `base_url` 必须是 `http` 或 `https` URL。
3. `priority` 为整数，约定数值越小优先级越高。
4. `source_type` 必须在首期允许列表内。
5. 首期不允许提交任何“需要登录或绕过限制”的额外配置字段。

### 更新请求 `JobSourceUpdate`

字段全部可选：

- `name`
- `source_type`
- `base_url`
- `priority`
- `crawl_frequency`

说明：

1. 状态更新不走通用 `PATCH`，而走显式 activate / deactivate 动作。
2. 这样可以让操作意图更清晰，也更便于后续审计扩展。

### 响应 `JobSourceResponse`

字段：

- `id`
- `name`
- `source_type`
- `base_url`
- `priority`
- `crawl_frequency`
- `status`
- `last_run_at`
- `last_error`
- `created_at`
- `updated_at`

列表接口直接返回该结构数组，不另建复杂分页协议。

原因：

1. MVP 1 来源数量有限。
2. 先保持前后端实现最短路径。
3. 后续若来源量明显增长，再补分页不影响当前字段结构。

## 6.3 错误语义

服务层错误码建议：

- `job_source_not_found`
- `job_source_base_url_exists`
- `job_source_type_not_allowed`
- `job_source_invalid_url`
- `job_source_name_required`
- `job_source_priority_invalid`

HTTP 映射：

- `404`：`*_not_found`
- `409`：`*_exists`
- `400`：输入校验失败

## 7. 服务层设计

在 `backend/app/jobs/service.py` 中新增以下函数：

- `list_job_sources(session: Session) -> list[JobSource]`
- `get_job_source(session: Session, source_id: UUID) -> JobSource`
- `create_job_source(session: Session, payload: JobSourceInput) -> JobSource`
- `update_job_source(session: Session, source_id: UUID, payload: JobSourceUpdateInput) -> JobSource`
- `activate_job_source(session: Session, source_id: UUID) -> JobSource`
- `deactivate_job_source(session: Session, source_id: UUID) -> JobSource`
- `list_active_job_sources_for_crawling(session: Session) -> list[JobSource]`

### 7.1 `list_active_job_sources_for_crawling`

这是本 issue 最重要的约束入口。

规则：

1. 仅返回 `status == active` 的来源。
2. 按 `priority ASC, created_at ASC` 排序。
3. 不返回 `inactive`、`failed` 来源。

后续 `ISS-005` 的采集任务必须复用这个服务函数或其等价封装，而不是自行查询 `job_sources`。

### 7.2 URL 与来源类型校验

校验放在 service 层，不仅依赖 Pydantic：

1. 防止测试或未来内部调用绕过 API schema。
2. 保证“业务允许来源类型列表”集中在一处。
3. 降低前后端分叉风险。

### 7.3 停用行为

`deactivate_job_source` 仅更新：

- `status = inactive`
- `updated_at`

不会：

1. 删除 `RawJob`
2. 清空 `last_run_at`
3. 清空 `last_error`

原因是来源停用应保留历史追溯和最近采集状态。

## 8. 前端设计

## 8.1 页面路由

新增运营页：

- `frontend/app/operator/job-sources/page.tsx`

页面职责：

1. 展示来源列表。
2. 打开“新建来源”表单。
3. 打开“编辑来源”表单。
4. 触发启用 / 停用动作。
5. 展示最近采集状态。

首期不强制新增全局后台布局；可在页面内自带局部标题、说明和表格布局。

## 8.2 数据加载方式

优先采用 Next.js App Router 的服务器端 `fetch`：

1. 服务端读取 `NEXT_PUBLIC_API_BASE_URL` 或同源 API 基址。
2. 页面首屏直接拉取 `GET /dev/job-sources`。
3. 创建、编辑、启停操作使用 server action 或 route handler 调用后端 API。

取舍：

1. 这样能避免首期引入额外客户端请求库。
2. 与当前前端骨架的轻量模式一致。
3. 后续如果运营页增多，再统一抽 API client。

## 8.3 页面信息结构

列表列建议：

- 名称
- 来源类型
- URL
- 优先级
- 采集频率
- 状态
- 最近采集时间
- 最近失败原因
- 操作

表单字段：

- `name`
- `source_type`
- `base_url`
- `priority`
- `crawl_frequency`

交互要求：

1. `source_type` 下拉只展示首期允许 6 个值。
2. `priority` 使用数字输入。
3. `base_url` 输入失败时展示明确错误。
4. 列表中状态标签区分 `active` / `inactive` / `failed`。
5. 若 `last_error` 为空，显示 `-` 或 `No recent error` 等占位文本。

## 8.4 视觉与信息表达

在不引入完整设计系统的前提下，页面应：

1. 保持现有项目简洁风格。
2. 清楚强调“来源是否参与采集”的状态。
3. 把最近失败原因作为可扫描信息，而不是藏进折叠层。

原因：

1. 这页的核心价值是运营排查。
2. 来源状态和最近错误是主任务信息，不应被弱化。

## 9. 权限与状态流转

## 9.1 权限边界

本 issue 不建立正式鉴权中间件，但设计上以 `operator` 为目标角色。

落地方式：

1. 后端 service / router 先不强制读取真实登录态。
2. 技术设计预留一个最小 helper，例如 `require_operator` 的复用点。
3. 当前 dev 路由可默认视为开发态运营入口。

后续 `ISS-013` 或正式认证接入时，再把该入口切到真实 operator 权限。

## 9.2 状态流转

来源状态流转限定为：

- `active -> inactive`
- `inactive -> active`
- `active -> failed`
- `failed -> active`
- `failed -> inactive`

其中：

1. `active <-> inactive` 由运营手工操作。
2. `failed` 由后续采集任务或人工修复逻辑写入，本 issue 主要负责展示兼容。

## 10. 错误处理

后端：

1. 对重复 `base_url` 返回 `409`。
2. 对不允许来源类型返回 `400`。
3. 对非法 URL 返回 `400`。
4. 对不存在来源返回 `404`。

前端：

1. 表单提交失败后显示后端错误详情。
2. 启用 / 停用失败时保留当前列表数据并提示失败。
3. 空列表时展示引导文案，提示先创建来源。

## 11. 可观测性与审计

本 issue 不新增独立审计表，但要充分复用现有字段：

1. `created_at` / `updated_at` 记录来源配置变更时间。
2. `last_run_at` / `last_error` 记录最近采集结果摘要。
3. API 请求继续经过现有 `api_request_logging_middleware`。

后续 `ISS-033` 可进一步补“谁修改了来源”的审计能力；本 issue 不提前设计 `updated_by` 等字段，避免扩大范围。

## 12. 测试计划

## 12.1 后端单元测试

新增 `backend/tests/test_job_source_services.py`，覆盖：

1. 成功创建来源。
2. 禁止创建不允许的 `source_type`。
3. 禁止重复 `base_url`。
4. 停用来源后 `status` 变为 `inactive`。
5. `list_active_job_sources_for_crawling` 只返回 `active` 来源。
6. 返回结果按 `priority ASC` 排序。

## 12.2 后端 API 测试

新增 `backend/tests/test_job_source_api.py`，覆盖：

1. `POST /dev/job-sources` 创建公司官网来源成功。
2. `POST /dev/job-sources` 创建学校就业网来源成功。
3. `PATCH /dev/job-sources/{id}` 可修改类型、URL、优先级、采集频率。
4. `POST /dev/job-sources/{id}/deactivate` 成功停用来源。
5. `GET /dev/job-sources/{id}` 返回 `last_run_at`、`last_error`。
6. 非法输入返回正确状态码。

## 12.3 前端测试

新增 `frontend/tests/job-sources.test.mjs`，覆盖最小渲染与交互：

1. 来源列表能渲染后端返回的来源记录。
2. 来源状态和最近采集状态字段能显示。
3. 表单能渲染首期允许的 6 个来源类型。

首期不强求完整浏览器级 E2E；以最小页面渲染验证为主。

## 12.4 手工验证路径

1. 通过 `ISS-003` 现有 dev 路由创建一个 `operator` 账号。
2. 进入前端 `/operator/job-sources` 页面。
3. 新建一个 `company_careers` 来源。
4. 新建一个 `school_job_board` 来源。
5. 编辑其中一个来源的 `priority` 与 `crawl_frequency`。
6. 停用一个来源，并确认列表状态变为 `inactive`。
7. 调用后端 active-source 服务或等价 API，确认被停用来源不在可采集集合中。
8. 人工写入或伪造 `last_run_at` / `last_error` 后确认页面可展示最近状态。

## 13. 实施清单

1. 在 `backend/app/jobs/service.py` 增加 `JobSource` 输入模型、校验逻辑和 CRUD 服务函数。
2. 在 `backend/app/jobs/router.py` 增加 `JobSource` 的 dev API。
3. 在 `backend/app/main.py` 继续复用现有 router 注册，不新增额外应用层拆分。
4. 新增后端 service 测试与 API 测试。
5. 在前端新增 `/operator/job-sources` 页面。
6. 为页面补充来源列表、表单、启停操作和错误展示。
7. 新增最小前端测试。
8. 运行后端 `pytest` 与前端 `test` / `typecheck` / `lint` 相关验证。

## 14. 剩余风险

1. 当前前端没有统一组件库，来源表单和表格可能先以原生/轻量结构实现，视觉一致性较弱，但有利于快速交付。
2. 当前 API 为 dev 路由，后续切换到正式运营端路径时需要一次接口平移。
3. 如果未来确认 `enterprise_direct` 需要在运营端配置，则要单独补业务边界和 UI 说明，不能直接在本 issue 偷渡放开。
4. “最近采集状态”当前只依赖 `JobSource` 表字段；若后续状态改为任务表聚合，需要额外适配，但不会破坏本期页面主结构。

## 15. 下一步

进入 Step 3 Implementation Plan，拆解：

1. 后端服务与 API 文件修改顺序。
2. 前端页面与测试落地顺序。
3. “停用来源不参与采集读取”的验证顺序。
4. 最小手工验收路径。
