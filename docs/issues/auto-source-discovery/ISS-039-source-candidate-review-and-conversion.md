# ISS-039 实现候选来源运营审核与转正式来源

## 1. 目标

为运营提供候选来源审核入口，并支持将通过验证的 `DiscoveredSourceCandidate` 转换为正式 `JobSource`，进入现有采集链路。

## 2. 背景

自动发现和自动验证只能降低人工成本，不能替代首版运营兜底。需要有页面让运营查看候选来源、验证结果、失败原因、样本职位数量和置信分，并决定批准、拒绝或转正式来源。

## 3. 范围内

1. 后端提供候选来源列表 API。
2. 后端提供候选来源详情 API。
3. 后端提供批准、拒绝、重新验证、转正式 `JobSource` API。
4. 前端新增运营候选来源页面。
5. 页面支持按状态、域名、来源类型推测值、置信分筛选。
6. 页面展示验证摘要、失败原因和最近验证时间。
7. 转正式来源时创建 `JobSource`，并写回 `approved_job_source_id`。
8. 增加 API 测试和前端基础测试。

## 4. 范围外

1. 不实现自动发现任务本身。
2. 不实现候选验证任务本身。
3. 不自动激活高分来源。
4. 不实现复杂批量审核。
5. 不接入 LLM。

## 5. 建议页面

新增前端路由：

```text
/operator/source-candidates
/operator/source-candidates/[candidateId]
```

列表页建议展示：

1. URL / domain。
2. `source_type_guess`。
3. `status`。
4. `confidence_score`。
5. `sample_job_count`。
6. `validation_status`。
7. `last_checked_at`。
8. 操作：查看、批准、拒绝、重新验证、转正式来源。

更细的前端信息结构、状态、表单和测试边界见：

```text
docs/issues/auto-source-discovery/frontend-design.md
```

## 6. 转正式来源规则

1. 只有 `pending_review` 或 `approved` 状态可以转正式来源。
2. 若 `url` 已经对应现有 `JobSource.base_url`，应绑定已有来源而不是重复创建。
3. 新建 `JobSource` 时：
   - `name` 可来自页面标题、域名或运营输入。
   - `source_type` 来自 `source_type_guess`，允许运营调整。
   - `base_url` 来自候选 `url`。
   - `status` 首版建议为 `inactive`，由运营确认后启用。
4. 转换成功后候选状态变为 `converted`。

## 7. 依赖

1. `ISS-036`：候选来源池。
2. `ISS-038`：候选来源验证任务。
3. `ISS-013`：已有运营端页面基础。

## 8. 工具边界

本 issue 不引入新的抓取、搜索或 AI 工具。

实现要求：

1. 后端只消费 `ISS-036` 到 `ISS-038` 已经产生的候选、验证摘要和状态。
2. 前端只负责展示、筛选、审核和转正式来源。
3. 转正式 `JobSource` 后，后续抓取仍进入现有采集链路或 `ISS-041` 后的混合抓取管线。
4. 不在审核页面直接调用 `Scrapy`、`Crawlee`、`Playwright`、`Crawl4AI`、`Firecrawl` 或外部搜索 API。

## 9. 验收标准

1. 运营可以查看候选来源列表。
2. 运营可以查看候选详情和验证摘要。
3. 运营可以拒绝候选并填写原因。
4. 运营可以批准候选。
5. 运营可以将候选转为正式 `JobSource`。
6. 已存在相同 `base_url` 的来源不会重复创建。
7. 转换后的候选能追踪到 `JobSource.id`。
8. 前端页面能在空态、加载失败和正常数据下正确展示。
