# ISS-036 建立候选职位来源池数据模型与状态机

## 1. 目标

新增候选职位来源池，让自动发现结果先进入受控候选表，再由验证任务和运营审核决定是否转为正式 `JobSource`。

## 2. 背景

当前 `JobSource` 是正式采集来源，已经被现有抓取链路消费。如果自动发现结果直接写入 `JobSource`，会带来低质量来源、重复来源和不可追踪来源进入正式采集的问题。

因此需要在 `JobSource` 前增加 `DiscoveredSourceCandidate` 作为缓冲层。

## 3. 范围内

1. 新增 `DiscoveredSourceCandidate` 数据模型。
2. 定义候选来源状态机。
3. 定义候选来源与正式 `JobSource` 的关系。
4. 定义 URL 去重、域名归一化和置信度字段。
5. 提供基础 service/repository 方法，支持创建、查询、更新状态。
6. 增加模型、迁移和单元测试。

## 4. 范围外

1. 不实现自动发现任务。
2. 不实现候选来源验证任务。
3. 不实现前端审核页面。
4. 不接入 LLM。
5. 不改现有 `JobSource` 抓取行为。

## 5. 建议数据模型

建议新增 `DiscoveredSourceCandidate`：

| 字段 | 说明 |
| --- | --- |
| `id` | UUID 主键 |
| `url` | 候选来源 URL，必须归一化 |
| `domain` | 归一化域名 |
| `title` | 页面标题或发现时的标题 |
| `source_type_guess` | 推测来源类型，对齐 `JobSourceType` |
| `discovery_method` | `search`, `seed_expansion`, `directory`, `manual_seed`, `historical_feedback` |
| `discovery_query` | 触发发现的关键词、种子 URL 或规则摘要 |
| `status` | 候选状态 |
| `confidence_score` | 0 到 100 的置信分 |
| `validation_status` | 最近验证状态 |
| `sample_job_count` | 最近验证得到的样本职位数量 |
| `rejection_reason` | 拒绝或验证失败原因 |
| `last_checked_at` | 最近验证时间 |
| `approved_job_source_id` | 转为正式 `JobSource` 后的关联 ID |
| `metadata` | 发现和验证过程的扩展信息 |
| `created_at` / `updated_at` | 标准时间字段 |

## 6. 状态机

候选来源状态建议：

```text
new -> validating -> pending_review -> approved -> converted
new -> validating -> rejected
pending_review -> rejected
approved -> converted
```

状态语义：

1. `new`：刚发现，尚未验证。
2. `validating`：验证任务处理中。
3. `pending_review`：验证通过但需要运营确认。
4. `approved`：运营或策略已批准，可以转正式来源。
5. `converted`：已经创建或绑定正式 `JobSource`。
6. `rejected`：验证失败或运营拒绝。

## 7. 唯一约束与索引

建议约束：

1. `url` 唯一，避免同一候选重复入池。
2. `approved_job_source_id` 可空外键，指向 `JobSource.id`。
3. `status`、`domain`、`confidence_score`、`last_checked_at` 建索引，支持运营筛选。

## 8. 本 issue 工具要求

本 issue 建议在本阶段引入以下工具：

1. `tldextract`：用于从候选 URL 中提取稳定 domain，避免手写域名解析规则。
2. `w3lib`：用于 URL canonicalization，统一处理 scheme、host、path、query 排序和常见追踪参数噪音。

实现要求：

1. `DiscoveredSourceCandidate.url` 入库前必须经过统一归一化。
2. `DiscoveredSourceCandidate.domain` 必须来自统一 domain extraction 方法。
3. URL/domain 归一化逻辑应封装为可测试 helper，供 `ISS-037` 和 `ISS-038` 复用。

本 issue 不引入 `Scrapy`、`Crawlee`、`Playwright`、`Crawl4AI` 或 `Firecrawl`。

## 9. 依赖

1. `ISS-004`：已有 `JobSource` 管理能力。
2. `ISS-005`：已有原始职位采集任务。
3. `ISS-033`：已有任务状态和审计基础。

## 10. 验收标准

1. 数据库迁移可以从空库成功执行。
2. 可以创建一个 `DiscoveredSourceCandidate`。
3. 重复 URL 不会重复创建候选记录。
4. 可以按状态、域名、来源类型推测值查询候选来源。
5. 可以从 `new` 更新到 `validating`、`pending_review`、`rejected`。
6. 已转正式来源的候选可以追踪到 `JobSource.id`。
7. 单元测试覆盖创建、去重、状态流转和查询。
8. 单元测试覆盖 URL canonicalization 和 domain extraction。
