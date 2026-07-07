# ISS-004 Issue Brief：实现职位来源配置管理

## 1. Issue 信息

- Issue ID：`ISS-004`
- 标题：实现职位来源配置管理
- 类型：Standard business feature / data pipeline support
- 模块：`M04` 职位来源配置模块、`M15` 运营后台模块
- MVP 阶段：MVP 1
- 优先级：P0
- 依赖：`ISS-002`、`ISS-003`

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/issue-workflow/01-issue-briefs/ISS-002-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-002-technical-design.md`
- `docs/issue-workflow/01-issue-briefs/ISS-003-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-003-technical-design.md`
- `backend/app/models/jobs.py`
- `backend/app/users/service.py`
- `backend/app/users/router.py`

## 3. 问题陈述

`ISS-002` 已经建立 `JobSource` 基础数据模型，并为 `RawJob.source_id` 提供了来源追溯能力；`ISS-003` 已经补齐 `operator` 角色与开发态账号能力。但当前系统仍缺少让运营方实际管理职位采集来源的可用功能：没有来源 CRUD API，没有面向运营的来源列表与表单，也没有一套明确的“停用来源后不再被采集任务读取”的可执行约束。

如果不先完成 `ISS-004`，后续 `ISS-005` 的采集任务无法基于受控来源清单执行，`ISS-013` 的运营后台也缺少最小可用的数据管理入口。系统虽有 `job_sources` 表，但还没有把数据模型转化成运营能力和采集入口治理能力。

## 4. 用户或系统价值

1. 让运营方可以在系统内维护公司官网、学校就业网等可采集来源，而不是依赖手工数据库操作。
2. 为后续采集任务提供“只读取启用来源”的受控输入集合，减少误采、脏采和不可追溯采集。
3. 让来源配置和最近采集状态同屏可见，便于排查来源失效、页面变更、URL 填写错误等问题。
4. 为 `ISS-005`、`ISS-006`、`ISS-013` 提供稳定的来源管理与状态展示基础。

## 5. 范围内

1. 后端提供 `JobSource` 的创建、列表、详情、更新、启用、停用能力。
2. 后端 API 支持维护以下字段：`name`、`source_type`、`base_url`、`priority`、`crawl_frequency`、`status`。
3. 来源类型范围限定为：
   - `company_careers`
   - `school_job_board`
   - `college_job_board`
   - `enterprise_public_page`
   - `job_site_public_page`
   - `api`
4. 后端响应中展示最近一次采集相关状态字段，至少包括 `last_run_at`、`last_error`，并为前端详情展示提供稳定结构。
5. 采集读取约束前置落地：为后续采集服务提供只读取 `active` 来源的查询入口、服务函数或明确复用接口。
6. 前端运营页提供来源列表页和来源表单，支持创建、编辑、启用/停用操作。
7. 前端在列表或详情区域展示最近采集状态，包括最近采集时间和失败原因。
8. 运营能力以 `operator` 角色为入口边界；首期可复用开发态或简化角色判断，不要求完整生产级鉴权系统。

## 6. 范围外

1. 不实现真正的采集执行逻辑、调度器或抓取适配器；这些属于 `ISS-005`。
2. 不支持需要登录、验证码、反爬绕过、受限会话或浏览器对抗能力的来源。
3. 不实现异常职位处理、异常职位列表或职位审核流程；这些属于 `ISS-011`、`ISS-013`、`ISS-031`。
4. 不实现来源健康探测自动修复、自动重试策略或复杂监控面板。
5. 不引入新的权限体系、SSO、登录态或外部依赖。
6. 不扩展到来源级别的复杂解析规则配置、CSS selector 配置或字段映射 DSL。

## 7. 依赖与前置条件

1. `ISS-002` 已提供 `job_sources`、`raw_jobs` 及相关 ORM / migration 基础。
2. `backend/app/models/jobs.py` 已包含 `JobSource`、`RawJob`，字段中已有 `source_type`、`base_url`、`priority`、`crawl_frequency`、`status`、`last_run_at`、`last_error`。
3. `ISS-003` 已提供 `operator` 角色识别与开发态账号能力，可作为运营端入口基础。
4. 前端当前仍是最小骨架，运营来源页预计需要在现有 Next.js 工程中新增页面与表单状态管理。
5. 若现有 `JobSourceType` 枚举包含超出本 issue 首期范围的值，技术设计需要明确是保留兼容、限制写入，还是拆分显示逻辑。

## 8. 验收标准

1. 运营方可以创建一个公司官网来源。
2. 运营方可以创建一个学校就业网来源。
3. 运营方可以编辑来源的类型、URL、优先级、采集频率。
4. 运营方可以启用 / 停用来源。
5. 停用来源后，采集任务不会读取该来源。
6. 来源详情或来源列表可以展示最近采集时间。
7. 来源详情或来源列表可以展示最近失败原因。

## 9. 风险与开放问题

1. 当前 `JobSourceType` 在模型中可能包含 `enterprise_direct` 等超出本 issue 首期允许范围的枚举值；技术设计需要决定 API / 前端是限制可选值，还是同步调整模型枚举。
2. 现有后端尚未看到 `JobSource` 专属 router / service，技术设计需要确定落在 `backend/app/jobs/` 还是新增独立 `job_sources` 模块，以兼顾当前仓库边界和后续采集职责。
3. 当前前端只有基础页面骨架，运营来源页的路由、布局和 API 调用模式需要先与现有 Next.js 结构对齐，避免为单页引入过重抽象。
4. “停用来源后采集任务不会读取该来源” 在本 issue 中更适合落为服务层查询约束和测试保护，而不是提前实现完整任务流程。
5. 最近采集状态目前主要由 `last_run_at`、`last_error` 承载；若后续 `ISS-033` 需要更细粒度任务状态，本 issue 应避免过度承诺最终状态模型。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. `JobSource` API 路由、schema、service 边界。
2. 允许写入的 `source_type` 范围与现有枚举兼容策略。
3. “停用来源不参与采集读取”的服务接口与测试保护方式。
4. 运营前端来源列表页、来源表单、状态展示的信息结构。
5. 与 `ISS-005`、`ISS-013` 的边界，避免本 issue 过度吞并后续功能。
