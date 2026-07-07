# 自动来源发现与采集治理前端设计

## 1. 文档目的

本文细化 `ISS-039`、`ISS-040`、`ISS-043` 对应的运营端前端设计，作为后续进入 `docs/issue-workflow/02-technical-designs/` 和代码实现前的页面边界说明。

本文不是视觉稿，也不替代 code-ready technical design。它用于明确页面、信息结构、操作流程、状态展示、API 对接和测试范围。

## 2. 设计基调

当前运营端已经使用 `ops-shell`、`ops-hero`、`source-card`、`source-table`、`source-form` 等工作台式布局。新页面应延续该风格：

1. 信息密度优先，适合运营反复筛选、审核和排查。
2. 页面以表格、筛选、详情和操作记录为主。
3. 不做营销式 hero，不引入大面积装饰图形。
4. 操作按钮要有明确结果反馈，危险操作需要确认或原因输入。
5. 移动端允许横向滚动表格，桌面端优先保证扫描效率。

## 3. 页面总览

| 路由 | 对应 issue | 页面目标 |
| --- | --- | --- |
| `/operator/source-candidates` | ISS-039 | 候选来源列表、筛选、审核入口 |
| `/operator/source-candidates/[candidateId]` | ISS-039 | 候选详情、验证摘要、样本结果、审核和转正式来源 |
| `/operator/source-discovery-configs` | ISS-040 | seed URL、关键词、目录发现配置的 CRUD 和手动触发 |
| `/operator/job-sources` | ISS-043 | 在现有正式来源列表补充健康度摘要 |
| `/operator/job-sources/[sourceId]` | ISS-043 | 在现有来源详情补充健康度、失败趋势和治理建议 |

## 4. 导航入口

现有 `/operator/job-sources` 的“运营入口”区域应新增链接：

1. `候选来源审核` -> `/operator/source-candidates`
2. `来源发现配置` -> `/operator/source-discovery-configs`

在新页面顶部也应提供返回入口：

1. 返回 `职位来源列表`
2. 进入 `异常职位`
3. 进入 `信息不完整职位`

## 5. 候选来源列表页

### 5.1 路由

```text
/operator/source-candidates
```

### 5.2 页面目标

让运营快速判断哪些候选来源值得进入详情审核，哪些可以拒绝或重新验证。

### 5.3 数据来源

建议 API：

```text
GET /dev/source-candidates
```

建议 query 参数：

| 参数 | 说明 |
| --- | --- |
| `status` | 候选状态 |
| `domain` | 域名关键词 |
| `source_type_guess` | 来源类型推测 |
| `validation_status` | 验证状态 |
| `min_confidence_score` | 最低置信分 |
| `max_confidence_score` | 最高置信分 |
| `sort` | `last_checked_at_desc`, `confidence_desc`, `created_at_desc` |
| `page` / `page_size` | 分页 |

### 5.4 顶部摘要

页面顶部建议展示 4 个摘要数字：

1. 待审核候选数：`pending_review`
2. 高置信候选数：`confidence_score >= 70`
3. 验证失败候选数：`rejected`
4. 今日新增候选数

### 5.5 筛选区

筛选区使用紧凑表单：

1. 状态 select：`new`、`validating`、`pending_review`、`approved`、`converted`、`rejected`
2. 来源类型 select：复用 `JobSourceType`
3. 域名 input
4. 最低置信分 number input
5. 验证状态 select
6. 排序 select
7. `筛选` button
8. `清空` link/button

首版可以通过 query string 驱动筛选，保持 server component 实现简单。

### 5.6 表格列

候选来源列表表格建议列：

| 列 | 说明 |
| --- | --- |
| URL | 候选 URL，长文本换行 |
| Domain | 候选域名 |
| 类型推测 | `source_type_guess` |
| 状态 | `status` badge |
| 置信分 | 0 到 100，低于 50 标红，50-69 标黄，70+ 标绿 |
| 样本职位数 | `sample_job_count` |
| 验证状态 | `validation_status` |
| 最近验证 | `last_checked_at` |
| 失败原因 | `rejection_reason` 摘要 |
| 操作 | 查看、批准、拒绝、重新验证 |

### 5.7 行内操作

列表页只放高频轻量操作：

1. `查看`：跳转详情页。
2. `批准`：仅对 `pending_review` 状态显示。
3. `拒绝`：需要填写简短原因；首版可使用详情页操作，列表页只提供跳转。
4. `重新验证`：对 `rejected`、`pending_review`、`new` 可用。

为了减少误操作，`转正式来源` 不建议放在列表页，放到详情页执行。

### 5.8 空态与错误态

空态：

1. 无候选来源：提示先创建发现配置或手动触发发现任务。
2. 筛选无结果：提示调整筛选条件。

错误态：

1. API 请求失败：显示“候选来源加载失败”，保留返回来源列表入口。
2. 操作失败：显示简短错误摘要，保留当前筛选条件。

## 6. 候选来源详情页

### 6.1 路由

```text
/operator/source-candidates/[candidateId]
```

### 6.2 页面目标

让运营能基于完整证据决定：批准、拒绝、重新验证，或转为正式 `JobSource`。

### 6.3 数据来源

建议 API：

```text
GET /dev/source-candidates/{candidate_id}
```

建议响应包含：

1. 候选基础字段。
2. 验证摘要。
3. 样本职位链接。
4. 最近任务事件。
5. 已关联的 `JobSource` 信息。

### 6.4 信息结构

详情页建议分为 5 个区域：

1. 基础信息：URL、domain、title、来源类型推测、发现方式、发现 query、创建时间。
2. 验证摘要：状态、置信分、样本职位数、最近验证时间、失败原因。
3. 样本结果：样本职位标题、URL、是否抽到描述、抽取方式。
4. 审核操作：批准、拒绝、重新验证、转正式来源。
5. 审计记录：最近 task events 或状态变更记录。

### 6.5 审核操作

建议 API：

```text
POST /dev/source-candidates/{candidate_id}/approve
POST /dev/source-candidates/{candidate_id}/reject
POST /dev/source-candidates/{candidate_id}/validate
POST /dev/source-candidates/{candidate_id}/convert-to-job-source
```

操作规则：

1. `批准`：仅 `pending_review` 可用。
2. `拒绝`：需要 `rejection_reason`，对 `new`、`pending_review`、`approved` 可用。
3. `重新验证`：对非 `validating` 状态可用。
4. `转正式来源`：仅 `pending_review` 或 `approved` 可用。

### 6.6 转正式来源表单

转正式来源时要允许运营确认字段：

| 字段 | 默认值 | 要求 |
| --- | --- | --- |
| `name` | `title` 或 `domain` | 必填 |
| `source_type` | `source_type_guess` | 必填，可调整 |
| `base_url` | candidate `url` | 必填，不建议编辑，首版可只读 |
| `priority` | 100 | 必填 |
| `crawl_frequency` | 空或 `daily` | 可选 |
| `status` | `inactive` | 首版默认 inactive |

提交成功后：

1. 候选状态变为 `converted`。
2. 页面展示关联的 `JobSource.id`。
3. 提供跳转 `/operator/job-sources/[sourceId]` 的链接。

### 6.7 禁用与冲突状态

1. 如果候选已 `converted`，隐藏批准、拒绝、转正式来源，只展示正式来源链接。
2. 如果候选正在 `validating`，禁用审核动作，只允许查看。
3. 如果后端发现相同 `base_url` 已存在，应展示“已绑定现有来源”，而不是报通用失败。

## 7. 来源发现配置页

### 7.1 路由

```text
/operator/source-discovery-configs
```

### 7.2 页面目标

让运营维护自动发现入口，并手动触发发现任务。

### 7.3 数据来源

建议 API：

```text
GET /dev/source-discovery-configs
POST /dev/source-discovery-configs
PATCH /dev/source-discovery-configs/{config_id}
POST /dev/source-discovery-configs/{config_id}/activate
POST /dev/source-discovery-configs/{config_id}/deactivate
POST /dev/source-discovery-configs/{config_id}/run
```

### 7.4 新增配置表单

字段：

| 字段 | 控件 | 要求 |
| --- | --- | --- |
| `name` | text input | 必填 |
| `discovery_type` | select | `seed_url`, `keyword`, `directory` |
| `seed_url` | URL input | `seed_url` / `directory` 类型必填 |
| `keyword` | text input | `keyword` 类型必填 |
| `source_type_hint` | select | 可选，复用 `JobSourceType` |
| `priority` | number input | 默认 100 |
| `max_depth` | number input | 默认 1 |
| `max_candidates_per_run` | number input | 默认 50 |

校验规则：

1. `discovery_type = seed_url` 时，`seed_url` 必填。
2. `discovery_type = directory` 时，`seed_url` 必填。
3. `discovery_type = keyword` 时，`keyword` 必填。
4. `max_depth` 首版限制为 0 或 1。
5. `max_candidates_per_run` 建议限制在 1 到 200。

### 7.5 配置列表表格

表格列：

| 列 | 说明 |
| --- | --- |
| 名称 | `name` |
| 类型 | `discovery_type` |
| Seed URL / Keyword | 根据类型展示 |
| 类型提示 | `source_type_hint` |
| 优先级 | `priority` |
| 状态 | `active` / `inactive` |
| 最大深度 | `max_depth` |
| 单次候选上限 | `max_candidates_per_run` |
| 最近运行 | `last_run_at` |
| 最近错误 | `last_error` |
| 操作 | 编辑、启停、手动触发 |

### 7.6 手动触发发现

点击 `手动触发` 后：

1. 后端创建发现任务。
2. 页面 revalidate 当前列表。
3. 当前行显示最近任务 ID 或最近运行时间。
4. 如果入队失败，展示 `last_error`。

首版不要求实时进度条。后续可在详情页或任务页展示 task events。

## 8. 来源健康度展示

### 8.1 现有来源列表增强

路由：

```text
/operator/job-sources
```

建议在现有表格新增列：

1. 健康度：0 到 100。
2. 健康状态：`healthy`、`watch`、`low_quality`、`abnormal`。
3. 7 天新增 RawJob。
4. 连续失败次数。

如果横向空间不足，可以把 7 天新增和连续失败合并为“健康摘要”。

### 8.2 现有来源详情增强

路由：

```text
/operator/job-sources/[sourceId]
```

建议新增“来源健康度”区域：

1. 健康分。
2. 抓取成功率。
3. 最近成功时间。
4. 最近失败原因。
5. 信息不完整比例。
6. 重复率。
7. 治理建议：继续观察、检查规则、暂停来源、重新验证。

### 8.3 颜色与文案

建议状态：

| 状态 | 分数 | 展示 |
| --- | --- | --- |
| `healthy` | 80-100 | 绿色 |
| `watch` | 60-79 | 黄色 |
| `low_quality` | 40-59 | 橙色 |
| `abnormal` | 0-39 | 红色 |

文案要具体，不只显示“异常”：

1. 连续抓取失败 3 次。
2. 7 天无新增职位。
3. 信息不完整比例高于 50%。
4. 重复率高于 70%。

## 9. 前端状态

所有页面都应覆盖：

1. 加载成功且有数据。
2. 加载成功但无数据。
3. API 请求失败。
4. 操作成功后 revalidate。
5. 操作失败但页面保持可用。
6. 后端返回字段缺失或时间格式异常时显示 `-`。

时间展示沿用现有 `formatTime()` 逻辑，中文本地化，`hour12: false`。

## 10. 权限与环境变量

首版延续当前开发态接口风格：

1. API base URL 使用 `NEXT_PUBLIC_API_BASE_URL`。
2. 需要记录 operator 行为的操作可复用 `NEXT_PUBLIC_OPERATOR_USER_ID`。
3. 如果缺少 `NEXT_PUBLIC_OPERATOR_USER_ID`，审核和转正式来源按钮应禁用或后端拒绝，页面要显示配置提示。

## 11. 组件和样式建议

首版可以复用现有 CSS class：

1. `ops-shell`
2. `ops-hero`
3. `source-layout`
4. `source-card`
5. `source-card-head`
6. `source-form`
7. `source-table-wrap`
8. `source-table`
9. `status-pill`
10. `empty-state`

建议新增少量通用 class：

1. `filter-bar`：筛选区网格布局。
2. `metric-strip`：顶部摘要数字。
3. `score-pill`：置信分和健康分。
4. `danger-zone`：拒绝、停用等风险操作区域。
5. `event-list`：任务事件和审核记录。

样式要求：

1. 表格最小宽度可以大于视口，通过横向滚动保证列不挤压。
2. URL 字段必须 `overflow-wrap: anywhere`。
3. badge 文本不能溢出。
4. 表单在移动端单列展示，桌面端可两列。

## 12. 前端测试范围

建议测试：

1. 候选来源列表空态。
2. 候选来源列表正常数据渲染。
3. 候选来源筛选参数拼接。
4. 候选详情页 `converted` 状态隐藏审核动作。
5. 转正式来源表单默认值正确。
6. 来源发现配置页新增表单按 `discovery_type` 校验字段。
7. 发现配置启停和手动触发按钮调用正确 endpoint。
8. 健康度分数映射到正确状态。

如果当前前端测试体系较轻，至少为关键纯函数补测试，例如：

1. `formatTime()`
2. `formatScoreStatus()`
3. `buildCandidateQueryString()`
4. `validateDiscoveryConfigForm()`

## 13. 实施顺序

建议前端随后端能力分阶段落地：

1. `ISS-039`：候选来源列表和详情页，依赖候选来源 API。
2. `ISS-040`：来源发现配置页，依赖配置 CRUD 和 run API。
3. `ISS-043`：增强现有 `job-sources` 列表与详情，展示健康度。

不要在 `ISS-036`、`ISS-037`、`ISS-038` 阶段提前实现完整前端页面。那几个 issue 应先完成数据模型、任务和验证结果，前端在 `ISS-039` 统一消费。
