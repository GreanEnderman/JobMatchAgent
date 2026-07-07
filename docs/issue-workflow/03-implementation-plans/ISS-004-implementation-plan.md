# ISS-004 Implementation Plan：实现职位来源配置管理

## 1. Issue 信息

- Issue ID：`ISS-004`
- 标题：实现职位来源配置管理
- 依据设计：`docs/issue-workflow/02-technical-designs/ISS-004-technical-design.md`
- 依赖：`ISS-002`、`ISS-003`

## 2. 预计变更文件

后端服务与路由：

- `backend/app/jobs/service.py`
- `backend/app/jobs/router.py`
- `backend/app/main.py`

后端模型与枚举：

- `backend/app/models/enums.py`（仅在需要补充枚举注释或辅助常量时修改）
- `backend/app/models/jobs.py`（仅在需要补充类型注释或辅助 property 时修改；默认不改 schema）

后端测试：

- `backend/tests/test_dev_account_api.py`
- 新增 `backend/tests/test_job_source_api.py`
- 新增 `backend/tests/test_job_source_services.py`

前端页面：

- 新增 `frontend/app/operator/job-sources/page.tsx`
- 可能新增 `frontend/app/operator/job-sources/actions.ts`
- 可能新增 `frontend/app/operator/job-sources/form.tsx`

前端测试：

- 新增 `frontend/tests/job-sources.test.mjs`

说明文档不在本步骤追加修改，除非实施中发现设计与计划有必须回填的偏差。

## 3. 构建顺序

1. 先完成后端 `JobSource` service 层，锁定输入校验、状态切换和 active-source 查询规则。
2. 再补后端 dev API 路由，让前端有稳定接口可接。
3. 接着补后端服务测试与 API 测试，优先把“停用来源不参与采集读取”用测试锁住。
4. 然后实现前端来源列表页与来源表单。
5. 最后补前端轻量测试、运行验证命令，并按验收标准做手工核对。

原因：

1. 该 issue 的核心业务约束在后端。
2. 前端交互依赖明确 API 结构。
3. 先锁定后端行为可以减少 UI 反复调整。

## 4. 后端实现顺序

## 4.1 `backend/app/jobs/service.py`

新增输入结构与服务函数：

1. `JobSourceInput`
2. `JobSourceUpdateInput`
3. `list_job_sources(session)`
4. `get_job_source(session, source_id)`
5. `create_job_source(session, payload)`
6. `update_job_source(session, source_id, payload)`
7. `activate_job_source(session, source_id)`
8. `deactivate_job_source(session, source_id)`
9. `list_active_job_sources_for_crawling(session)`

实现规则：

1. 首期允许来源类型固定为：
   - `company_careers`
   - `school_job_board`
   - `college_job_board`
   - `enterprise_public_page`
   - `job_site_public_page`
   - `api`
2. 统一在 service 层校验 `source_type`，禁止 `enterprise_direct` 被创建或编辑写入。
3. `base_url` 必须是 `http://` 或 `https://` 开头。
4. `name` 去首尾空格后不能为空。
5. `priority` 必须为整数；若当前实现需要更稳妥，可同时要求 `priority >= 0`。
6. `create_job_source()` 校验 `base_url` 唯一性。
7. `update_job_source()` 仅更新提交字段，不覆盖未传字段。
8. `activate_job_source()` 将状态改为 `active`。
9. `deactivate_job_source()` 将状态改为 `inactive`，保留 `last_run_at` 与 `last_error`。
10. `list_active_job_sources_for_crawling()` 仅返回 `active` 来源，并按 `priority ASC, created_at ASC` 排序。

## 4.2 `backend/app/jobs/router.py`

在现有 `jobs` dev router 中扩展 `JobSource` 接口：

1. `GET /dev/job-sources`
2. `POST /dev/job-sources`
3. `GET /dev/job-sources/{source_id}`
4. `PATCH /dev/job-sources/{source_id}`
5. `POST /dev/job-sources/{source_id}/activate`
6. `POST /dev/job-sources/{source_id}/deactivate`

实现要求：

1. 请求/响应 schema 直接定义在 router 文件内，保持当前项目风格。
2. 列表接口先返回数组，不做分页。
3. 详情和列表使用同一套 `JobSourceResponse` 结构。
4. 错误码映射延续现有 `_status_for_error()` 思路：
   - `*_not_found -> 404`
   - `*_exists -> 409`
   - 其他校验错误 -> `400`

## 4.3 `backend/app/main.py`

默认无需新增 router 注册，因为 `jobs.router` 已被主应用引用。

只需确认：

1. 新增的 `JobSource` 路由与现有 `JobTargetSchool` 路由共存。
2. `tags` 与 `prefix` 不引起冲突。

## 5. 数据迁移顺序

本 issue 默认不新增 migration。

执行策略：

1. 先严格复用现有 `JobSource` 表结构。
2. 如果编码中发现缺字段或字段类型无法满足需求，再暂停并回报，因为那将意味着 Step 2 设计与仓库现状不一致。
3. 只有在无法满足验收标准时才新增 migration；若发生这种情况，新增独立 revision，不能回写旧 migration。

当前预期下，`ISS-004` 是纯 service / API / UI issue，而非 schema issue。

## 6. 后端测试顺序

## 6.1 `backend/tests/test_job_source_services.py`

优先新增服务层测试，覆盖：

1. 创建 `company_careers` 来源成功。
2. 创建 `school_job_board` 来源成功。
3. 不允许创建 `enterprise_direct`。
4. 重复 `base_url` 创建失败。
5. 非法 URL 创建失败。
6. 停用来源后状态为 `inactive`。
7. 启用来源后状态为 `active`。
8. `list_active_job_sources_for_crawling()` 只返回 `active` 来源。
9. `list_active_job_sources_for_crawling()` 按 `priority` 升序返回。
10. 更新来源后 `priority`、`crawl_frequency` 等字段发生变化。

测试重点：

1. 把“停用来源后采集任务不会读取该来源”锁定在服务级别。
2. 这部分是整个 issue 最关键的回归保护。

## 6.2 `backend/tests/test_job_source_api.py`

新增 API 测试，模式参考 `test_dev_account_api.py`：

1. `POST /dev/job-sources` 创建公司官网来源成功。
2. `POST /dev/job-sources` 创建学校就业网来源成功。
3. `GET /dev/job-sources` 返回来源列表。
4. `GET /dev/job-sources/{id}` 返回 `last_run_at`、`last_error`。
5. `PATCH /dev/job-sources/{id}` 更新类型、URL、优先级、采集频率成功。
6. `POST /dev/job-sources/{id}/deactivate` 停用成功。
7. `POST /dev/job-sources/{id}/activate` 启用成功。
8. 非法 `source_type` 返回 `400`。
9. 重复 `base_url` 返回 `409` 或映射后的冲突状态。

如果当前 API 测试仍采用 monkeypatch service 的方式，也可以延续该方式做路由 smoke coverage；但至少要保证服务层已有真实业务测试。

## 6.3 已有测试文件调整

如有必要，补充 `backend/tests/test_dev_account_api.py`：

1. 只在复用公共 helper 时调整。
2. 不把 `JobSource` 的新测试塞进这个文件，避免职责混杂。

## 7. 前端实现顺序

## 7.1 页面骨架

新增 `frontend/app/operator/job-sources/page.tsx`：

1. 页面标题说明“职位来源配置管理”。
2. 首屏展示来源列表。
3. 页面内提供“新增来源”入口。
4. 行级提供“编辑”“启用/停用”按钮。

首版实现优先完整功能，不追求高度抽象组件化。

## 7.2 数据获取

优先直接在页面中用 `fetch` 获取后端数据：

1. 读取 `NEXT_PUBLIC_API_BASE_URL`，与现有首页保持一致。
2. `GET /dev/job-sources` 作为首屏数据源。
3. 创建/编辑/启停操作走 server action 或同文件异步函数封装。

如果页面文件过长，再拆到：

- `actions.ts`
- `form.tsx`

但不要为此建立新的全局 API client 层。

## 7.3 表单实现

表单字段：

1. `name`
2. `source_type`
3. `base_url`
4. `priority`
5. `crawl_frequency`

前端约束：

1. 下拉框只展示首期允许 6 种来源类型。
2. `priority` 为数字输入。
3. 保存失败时展示后端返回的错误信息。
4. 编辑态回填当前来源数据。

## 7.4 状态与采集信息展示

列表必须展示：

1. `status`
2. `last_run_at`
3. `last_error`

展示规则：

1. `last_run_at` 为空时显示占位符。
2. `last_error` 为空时显示占位符。
3. `inactive` 与 `failed` 状态视觉上应与 `active` 有明显区分。

## 8. 前端测试顺序

新增 `frontend/tests/job-sources.test.mjs`，延续当前轻量模式：

1. 读取 `frontend/app/operator/job-sources/page.tsx` 源码。
2. 断言页面包含“职位来源”相关文案。
3. 断言页面包含 6 种允许来源类型中的关键字。
4. 断言页面包含最近采集时间 / 最近失败原因等状态展示文案。

如果页面拆出表单文件，则测试可以直接读多个文件，但仍保持 Node 原生断言，不引入新测试库。

## 9. 手工验证路径

按验收标准执行：

1. 启动后端服务。
2. 调用 `POST /dev/job-sources` 创建一个 `company_careers` 来源。
3. 调用 `POST /dev/job-sources` 创建一个 `school_job_board` 来源。
4. 进入 `/operator/job-sources` 页面，确认两条来源都可见。
5. 编辑其中一个来源的 `base_url`、`priority`、`crawl_frequency`。
6. 停用其中一个来源。
7. 通过服务测试或等价查询确认该来源不再被 active-source 查询返回。
8. 人工写入或模拟 `last_run_at`、`last_error`，确认详情/列表显示最近采集状态。

## 10. 自动验证命令

后端：

```text
cd backend
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

前端：

```text
cd frontend
npm test
npm run lint
npm run typecheck
```

若某项命令因仓库现状或环境缺失无法运行，应如实记录，不跳过已可运行的验证。

## 11. 风险控制

1. 不改 `JobSource` 表结构，避免把本 issue 变成 schema 返工。
2. 不引入新依赖，不新建完整运营后台框架。
3. 不把采集执行逻辑提前塞进 `ISS-004`。
4. 不把 `enterprise_direct` 作为首期可选来源类型开放给前端或 API。
5. 若前端页面复杂度上升，只做有限拆分，不进行大规模组件抽象。

## 12. 完成标准

1. 后端存在 `JobSource` CRUD dev API。
2. 运营方可创建公司官网来源。
3. 运营方可创建学校就业网来源。
4. 运营方可编辑来源类型、URL、优先级、采集频率。
5. 运营方可启用 / 停用来源。
6. 停用来源后，active-source 查询不返回该来源。
7. 前端运营页可展示来源列表和来源表单。
8. 前端可展示最近采集时间和最近失败原因。
9. 后端测试与前端基础验证通过，或未通过项已明确说明原因。
