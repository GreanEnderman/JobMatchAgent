# ISS-039 候选来源审核与转正式来源 Issue Brief

## 来源引用

- `docs/issues/auto-source-discovery/ISS-039-source-candidate-review-and-conversion.md`
- `docs/issues/auto-source-discovery/frontend-design.md`
- `docs/issues/auto-source-discovery/ISS-036-discovered-source-candidate-model.md`
- `docs/issues/auto-source-discovery/ISS-038-source-candidate-validation-task.md`
- `docs/base/Architecture.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/PRD.md`

## Issue 类型判断

推断为标准业务功能 issue，但带有明显的数据管道边界约束。原因是本 issue 的核心输出是运营审核页面与配套审核 API，而不是新的发现任务或验证任务本身；同时它需要消费 `ISS-036` 与 `ISS-038` 已产出的候选来源、验证摘要和状态，并将审核通过的候选来源转换为正式 `JobSource`。

## 问题说明

当前自动来源发现与验证链路只能把潜在来源沉淀为 `DiscoveredSourceCandidate`，但还缺少一个面向运营的审核入口，把“发现结果”稳定接入现有正式采集体系。没有该入口时：

1. 运营无法集中查看候选来源的验证结果、失败原因、样本职位数量和置信分。
2. 运营无法执行批准、拒绝、重新验证、转正式来源等治理动作。
3. 自动发现链路与正式 `JobSource` 管理链路之间缺少受控转换步骤，容易导致重复创建来源或错误启用来源。

## 价值

1. 为运营提供可审计的来源治理入口，把自动发现结果转化为可人工把关的待审资产。
2. 让高质量候选来源能够低成本进入现有采集链路，缩短新增来源从发现到可用的路径。
3. 在正式创建 `JobSource` 前保留人工确认环节，降低错误来源、重复来源和低质量来源进入系统的风险。

## 范围内

1. 提供候选来源列表 API，支持按 `status`、`domain`、`source_type_guess`、`validation_status`、置信分等条件筛选。
2. 提供候选来源详情 API，返回候选基础信息、验证摘要、样本结果、最近事件和已关联 `JobSource` 信息。
3. 提供审核动作 API，包括批准、拒绝、重新验证、转正式 `JobSource`。
4. 新增运营端页面 `/operator/source-candidates` 与 `/operator/source-candidates/[candidateId]`。
5. 页面展示候选来源列表、详情、验证状态、失败原因、样本职位摘要与操作反馈。
6. 执行“转正式来源”时创建或绑定 `JobSource`，并回写 `approved_job_source_id`。
7. 处理相同 `base_url` 已存在时的复用逻辑，避免重复创建正式来源。
8. 为上述 API 与前端页面补充基础测试。

## 范围外

1. 不实现自动来源发现任务本身。
2. 不实现候选来源验证任务本身。
3. 不实现高分候选来源自动激活或跳过人工审核。
4. 不实现复杂批量审核、批量转换或批量运营动作。
5. 不在审核页面直接调用 `Scrapy`、`Crawlee`、`Playwright`、`Crawl4AI`、`Firecrawl` 或外部搜索 API。
6. 不扩展 `ISS-041` 的混合抓取管线能力，只负责把转换后的来源接入现有正式来源链路。

## 依赖

1. `ISS-036`：提供 `DiscoveredSourceCandidate` 数据模型、状态字段与候选来源池。
2. `ISS-038`：提供候选来源验证结果、验证摘要、失败原因与最近验证时间。
3. `ISS-013`：提供现有运营端页面基础与来源治理入口风格。
4. 现有 `JobSource` 域模型与正式来源管理页面，需要支持新建或绑定正式来源后的回跳与追踪。

## 验收标准

1. 运营可以查看候选来源列表，并通过筛选快速定位待审核项。
2. 运营可以查看候选来源详情、验证摘要、失败原因和样本职位结果。
3. 运营可以拒绝候选来源，并记录拒绝原因。
4. 运营可以批准候选来源。
5. 运营可以对允许的候选来源执行“转正式 `JobSource`”。
6. 当已存在相同 `base_url` 的正式来源时，系统复用已有 `JobSource`，而不是重复创建。
7. 转换完成后，候选来源可以追踪到对应的 `JobSource.id`，且候选状态更新为 `converted`。
8. 前端页面在空态、加载失败和正常数据场景下均能正确展示与反馈操作结果。

## 风险与未决问题

1. 需要在 Step 2 明确候选来源状态机与审核动作的精确约束，尤其是 `pending_review`、`approved`、`converted`、`rejected`、`validating` 之间的可达关系。
2. 需要在 Step 2 明确“重新验证”是同步触发、异步入队还是仅创建任务记录，以便设计 API 响应与前端反馈。
3. 需要在 Step 2 明确当候选来源绑定到已有 `JobSource` 时，是否允许运营修改 `name`、`source_type`、`priority` 等字段，还是仅展示复用结果。
4. 需要在 Step 2 对审计记录范围做出约束，至少明确要保留哪些状态变更与审核动作日志。
5. `frontend-design.md` 使用了 `/dev/source-candidates` 路径作为建议 API，Step 2 需要结合现有后端路由规范确认最终命名，不应直接假设已定稿。

## 推荐下一步

进入 Step 2 `Technical Design`，把候选来源审核与转换能力细化为代码级设计，重点明确：

1. 后端路由与请求/响应契约。
2. 候选来源状态机与动作权限。
3. `JobSource` 复用/创建逻辑与幂等处理。
4. 运营端列表页与详情页的数据装配、交互反馈和测试方案。
