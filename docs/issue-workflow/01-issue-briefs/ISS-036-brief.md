# ISS-036 建立候选职位来源池数据模型与状态机 Issue Brief

## 来源引用

- `docs/issues/auto-source-discovery/ISS-036-discovered-source-candidate-model.md`
- `docs/issues/auto-source-discovery/ISS-037-source-discovery-task.md`
- `docs/issues/auto-source-discovery/ISS-038-source-candidate-validation-task.md`
- `backend/app/models/jobs.py`
- `backend/app/models/enums.py`
- `backend/app/jobs/service.py`

## 问题说明

当前仓库中的正式来源模型是 `JobSource`，其 `base_url` 已直接参与抓取、入库与后续处理链路。若自动发现结果直接写入 `JobSource`，会把未验证、重复或不可追踪的来源混入正式采集池，增加抓取失败、脏数据和运营排查成本。

`ISS-036` 需要在正式 `JobSource` 之前新增 `DiscoveredSourceCandidate` 缓冲层，用于承接自动发现结果，并通过独立状态机、去重规则和与 `JobSource` 的关联关系，为后续 `ISS-037` 候选来源发现任务和 `ISS-038` 候选来源验证任务提供稳定基础。

## 价值

1. 将“发现到候选”与“候选到正式来源”拆开，降低正式抓取链路被低质量来源污染的风险。
2. 为自动发现、验证、审核、转换建立统一的数据落点，便于后续审计和运营处理。
3. 复用并对齐现有 `JobSourceType`、任务状态与模型约束，减少后续 issue 的实现分叉。

## 范围内

1. 新增 `DiscoveredSourceCandidate` 数据模型。
2. 定义候选来源状态机与状态流转约束。
3. 定义候选来源与正式 `JobSource` 的关联关系。
4. 定义 URL canonicalization、domain extraction、URL 去重与置信度等基础字段。
5. 提供基础 service/repository 能力，支持创建、查询和状态更新。
6. 增加数据库迁移与单元测试。
7. 将 URL/domain 归一化逻辑封装为可复用 helper，供 `ISS-037` 与 `ISS-038` 复用。

## 范围外

1. 不实现候选来源自动发现任务本身。
2. 不实现候选来源自动验证任务本身。
3. 不实现前端审核页面。
4. 不接入 LLM、浏览器抓取或真实搜索 API。
5. 不改变现有 `JobSource` 抓取与 `RawJob` 入库行为。

## 依赖

1. 已有 `JobSource` / `JobSourceType` / `SourceStatus` 模型与服务约束，作为候选来源与正式来源边界的参考基线。
2. `ISS-033` 的任务状态与审计基础，为后续候选发现/验证任务接入提供依赖。
3. `ISS-037` 和 `ISS-038` 将直接消费本 issue 提供的数据模型、状态字段和 URL/domain helper。
4. 建议引入 `w3lib` 与 `tldextract`，但仅用于本 issue 的基础归一化能力，不扩展到抓取框架选型。

## 验收标准

1. 数据库迁移可在空库成功执行。
2. 可以创建一条 `DiscoveredSourceCandidate` 记录。
3. 重复 URL 不会重复创建候选记录。
4. 支持按 `status`、`domain`、`source_type_guess` 查询候选来源。
5. 支持从 `new` 流转到 `validating`、`pending_review`、`rejected`，并为后续 `approved`、`converted` 预留约束。
6. 已转换的候选来源可以关联到 `JobSource.id`。
7. 单元测试覆盖创建、去重、状态流转、查询、URL canonicalization 和 domain extraction。

## 风险与未决问题

1. 现有仓库只有 `SourceStatus`，尚无候选来源专用状态枚举；Step 2 需要明确是新增 enum 还是复用字符串字段。
2. `approved` 与 `converted` 的边界需要在 Step 2 明确，避免后续 `ISS-039` 转正流程重复表达状态。
3. URL canonicalization 规则若定义过弱，会导致重复候选；若定义过强，可能误合并不同来源页面。
4. `confidence_score`、`validation_status` 和 `metadata` 的字段类型与约束需要在技术设计中精确定义，以兼容后续验证任务。

## 推荐下一步

进入 Step 2 Technical Design，细化 `DiscoveredSourceCandidate` 的表结构、索引/约束、状态枚举、迁移方案、service 接口以及与 `ISS-037` / `ISS-038` 的复用边界。
