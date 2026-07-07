# ISS-040 实现来源发现种子与关键词配置

## 1. 目标

为自动来源发现提供可运营维护的 seed URLs、关键词、目标域名和发现策略配置，避免发现任务依赖硬编码输入。

## 2. 背景

`ISS-037` 可以先用受控输入运行发现任务，但长期需要运营配置和调整发现入口。例如学校就业网目录、重点企业列表页、校招关键词、岗位关键词等。

## 3. 范围内

1. 新增来源发现配置模型。
2. 支持 seed URL、关键词、目标来源类型、优先级、启停状态。
3. 提供配置 CRUD API。
4. 提供手动触发某个配置发现任务的 API。
5. 前端提供运营配置页面。
6. 发现任务读取启用配置并生成候选来源。

## 4. 范围外

1. 不接入外部搜索引擎 API。
2. 不做复杂爬取深度策略。
3. 不自动转正式来源。
4. 不接入 LLM。

## 5. 建议模型

建议新增 `SourceDiscoveryConfig`：

| 字段 | 说明 |
| --- | --- |
| `id` | UUID 主键 |
| `name` | 配置名称 |
| `discovery_type` | `seed_url`, `keyword`, `directory` |
| `seed_url` | 种子 URL，可空 |
| `keyword` | 关键词，可空 |
| `source_type_hint` | 来源类型提示 |
| `priority` | 优先级 |
| `status` | `active` / `inactive` |
| `max_depth` | 最大扩散深度，首版建议 0 或 1 |
| `max_candidates_per_run` | 单次最大候选数量 |
| `last_run_at` | 最近运行时间 |
| `last_error` | 最近错误 |
| `metadata` | 扩展配置 |

## 6. 建议页面

新增前端路由：

```text
/operator/source-discovery-configs
```

页面支持：

1. 创建 seed URL 配置。
2. 创建关键词配置。
3. 启停配置。
4. 手动触发发现任务。
5. 查看最近运行时间和错误。

更细的前端信息结构、表单校验、列表字段和测试边界见：

```text
docs/issues/auto-source-discovery/frontend-design.md
```

## 7. 依赖

1. `ISS-036`：候选来源池。
2. `ISS-037`：候选来源发现任务。

## 8. 工具升级说明

本 issue 首版不要求接入真实搜索引擎 API，仍以运营维护的 seed URLs、keywords 和 directory 配置作为发现入口。

后续升级可评估：

1. `SearXNG`：自托管 metasearch，用于把关键词扩展为候选页面 URL。
2. SerpAPI 或其他外部搜索 API：用于提升候选来源发现覆盖面。
3. Common Crawl 或公开索引：用于批量发现历史网页中的招聘入口。

升级要求：

1. 外部搜索结果只能写入 `DiscoveredSourceCandidate`，不得直接创建 `JobSource`。
2. 搜索 API 调用必须记录 query、provider、耗时、失败原因和候选数量。
3. 搜索 API 必须有配额、超时和成本保护。

## 9. 验收标准

1. 运营可以创建、编辑、启停发现配置。
2. 启用配置可以被发现任务读取。
3. 手动触发配置后可以生成候选来源。
4. 停用配置不会被批量发现任务读取。
5. 配置运行失败时记录 `last_error`。
6. 测试覆盖配置 CRUD、启停、任务读取过滤。
