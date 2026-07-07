# ISS-038 实现候选来源自动验证任务

## 1. 目标

对 `DiscoveredSourceCandidate` 进行自动验证，判断候选页面是否像职位来源、是否可访问、是否能抽样得到职位链接或职位详情，并输出置信分与失败原因。

## 2. 背景

自动发现会产生噪音。候选来源必须经过验证，才能进入运营审核或转正式来源流程。

## 3. 范围内

1. 新增候选来源验证任务。
2. 验证页面可访问性、内容类型、页面标题和正文关键词。
3. 尝试提取职位链接样本。
4. 尝试抽取 1 到 3 条样本职位详情。
5. 计算 `confidence_score`。
6. 更新 `validation_status`、`sample_job_count`、`last_checked_at`、`rejection_reason`。
7. 根据验证结果更新候选状态为 `pending_review` 或 `rejected`。
8. 接入任务审计和测试。

## 4. 范围外

1. 不创建正式 `JobSource`。
2. 不写入 `RawJob`。
3. 不接入 LLM。
4. 不处理登录、验证码、付费、强反爬来源。
5. 不实现运营页面。

## 5. 验证维度

建议首版评分维度：

| 维度 | 分值建议 | 说明 |
| --- | --- | --- |
| 可访问性 | 20 | HTTP 2xx、非空页面 |
| 页面相关性 | 20 | 标题或正文包含招聘、职位、实习、校招等关键词 |
| 链接结构 | 20 | 能找到疑似职位链接 |
| 样本详情 | 25 | 能打开样本详情并抽到标题/描述 |
| 来源可信度 | 15 | 域名、路径、来源类型与发现方式可信 |

## 6. 状态规则

建议规则：

1. `confidence_score >= 70` 且 `sample_job_count > 0`：`pending_review`。
2. `confidence_score >= 50` 但无样本职位：`pending_review`，但标记低置信。
3. `confidence_score < 50`：`rejected`。
4. 网络失败、非 HTML、登录页、验证码页：`rejected`，写入明确 `rejection_reason`。

## 7. 与现有采集链路关系

验证任务可以复用现有抓取器的一部分能力，但不应直接调用正式 `crawl_job_source()` 写入 `RawJob`。验证结果只写回候选池，避免未批准来源进入正式数据链路。

## 8. 本 issue 工具要求

本 issue 建议在本阶段引入并完成以下工具接入：

1. `selectolax`：用于从候选页面和样本详情页提取链接、标题、正文片段和基础 DOM 信息。
2. `trafilatura`：用于抽取页面主正文，降低导航、页脚、广告文本对页面相关性评分的干扰。
3. `extruct`：用于优先抽取 JSON-LD、Microdata、RDFa、OpenGraph 等结构化数据，辅助识别职位详情页和职位字段。
4. `w3lib` / `tldextract`：复用 `ISS-036` 的 URL/domain 归一化 helper。

实现要求：

1. 验证任务先尝试结构化数据抽取，再使用 DOM 和正文规则评分。
2. `trafilatura` 和 `extruct` 的失败不得导致验证任务整体失败，应记录降级原因并继续执行基础规则。
3. 工具输出只用于候选验证，不写入 `RawJob`。

本 issue 不引入 `Playwright`、`Crawl4AI`、`Firecrawl` 或 LLM。动态页面兜底放到 `ISS-042`，AI 辅助识别放到 `ISS-044`。

## 9. 依赖

1. `ISS-036`：候选来源池。
2. `ISS-037`：候选来源发现任务。
3. `ISS-005`：现有抓取能力和抓取元数据经验。

## 10. 验收标准

1. 候选 URL 可访问且能抽取样本职位时，状态变为 `pending_review`。
2. 候选 URL 不可访问时，状态变为 `rejected` 并记录原因。
3. 验证任务会更新 `confidence_score`、`sample_job_count`、`last_checked_at`。
4. 验证任务不创建 `JobSource`，不写入 `RawJob`。
5. 任务状态和关键步骤写入 `task_events`。
6. 测试覆盖高分候选、低分候选、网络失败、无职位链接、重复验证。
7. 测试覆盖 `trafilatura` 正文抽取成功和失败降级。
8. 测试覆盖 `extruct` 结构化数据抽取成功和失败降级。
