# ISS-037 实现候选来源发现任务

## 1. 目标

实现最小可用的候选职位来源发现任务，自动从关键词、种子 URL 和简单页面扩散中发现可能的职位来源，并写入 `DiscoveredSourceCandidate`。

## 2. 背景

用户希望减少人工手动指定来源的成本。第一版不追求全网发现，而是先让系统基于受控输入产生候选来源，降低运营从 0 收集 URL 的工作量。

## 3. 范围内

1. 新增发现任务 service。
2. 支持从 seed URLs 抓取页面并提取候选链接。
3. 支持基于关键词生成候选发现请求的任务入口。
4. 使用 URL 路径关键词判断候选页面，例如 `jobs`, `careers`, `join-us`, `campus`, `recruit`, `intern`, `校招`, `招聘`, `实习`, `就业`。
5. 将候选写入 `DiscoveredSourceCandidate`，并记录 `discovery_method` 和 `discovery_query`。
6. 接入 `task_runs` / `task_events` 记录发现任务状态。
7. 增加不依赖真实外站的测试。

## 4. 范围外

1. 不调用真实搜索引擎 API。
2. 不接入 LLM。
3. 不验证候选是否真的能抓到职位。
4. 不创建正式 `JobSource`。
5. 不实现前端页面。

## 5. 任务输入

建议支持两类输入：

1. `seed_urls`：受控种子 URL 列表。
2. `keywords`：搜索关键词或业务关键词，首版可以只记录并生成任务上下文，不直接访问外部搜索引擎。

示例：

```json
{
  "seed_urls": ["https://example.edu.cn/jobs", "https://example.com"],
  "keywords": ["数据分析 实习", "校招 产品运营"],
  "max_depth": 1,
  "max_candidates": 50
}
```

## 6. 发现策略

第一版建议采用轻量规则：

1. 抓取 seed URL 的 HTML。
2. 提取同域链接或可信外链。
3. 对链接文本、URL path、页面标题进行关键词匹配。
4. 推测 `source_type_guess`。
5. 归一化 URL 后写入候选池。

## 7. 本 issue 工具要求

本 issue 建议在本阶段引入并完成以下工具接入：

1. `selectolax`：用于解析 seed 页面 HTML、提取 `<a>` 链接、读取页面标题和链接文本。
2. `w3lib`：用于链接归一化和相对链接转绝对链接后的 canonicalization。
3. `tldextract`：用于判断同域链接、记录候选 domain。

本 issue 继续使用现有 `httpx` 完成静态页面请求，继续使用现有 `Redis + RQ` 与 `task_runs` / `task_events` 记录异步任务状态。

本 issue 不接入真实搜索引擎 API。`SearXNG`、SerpAPI 或其他外部搜索 API 只作为 `ISS-040` 之后的升级评估项。

## 8. 失败处理

1. 单个 seed URL 抓取失败不应导致整个任务失败。
2. 失败需要写入 `task_events`。
3. 整个任务没有发现任何候选时，可以标记成功但摘要中记录 `candidate_count = 0`。
4. URL 解析失败、非 http/https 链接、明显文件资源链接应跳过。

## 9. 依赖

1. `ISS-036`：候选来源池。

## 10. 验收标准

1. 给定一个 fixture HTML，任务可以提取包含招聘关键词的链接。
2. 提取到的链接会写入 `DiscoveredSourceCandidate`。
3. 重复链接不会重复入库。
4. 每条候选记录包含 `discovery_method`、`discovery_query`、`domain`、`source_type_guess`。
5. 任务运行状态和摘要写入 `task_runs` / `task_events`。
6. 测试覆盖成功、重复、单 seed 失败、无候选四类场景。
7. 测试覆盖 `selectolax` 链接提取、`w3lib` URL 归一化和 `tldextract` domain 判断。
