# ISS-006 Issue Brief：实现 RawJob 原始职位存储与追溯

## 1. Issue 信息

- Issue ID：`ISS-006`
- 标题：实现 `RawJob` 原始职位存储与追溯
- 类型：Data model / foundation model
- 模块：`M05` 原始职位采集模块
- MVP 阶段：MVP 1
- 优先级：P0
- 依赖：`ISS-005`

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`
- `docs/base/PRD.md`
- `docs/issue-workflow/01-issue-briefs/ISS-005-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-005-technical-design.md`
- `docs/issue-workflow/03-implementation-plans/ISS-005-implementation-plan.md`
- `backend/app/models/jobs.py`
- `backend/app/jobs/crawling.py`
- `backend/app/jobs/router.py`
- `backend/tests/test_job_crawling_service.py`
- `backend/tests/fixtures/loader.py`

## 3. 问题陈述

`ISS-005` 已经把“按来源抓取职位并写入 `RawJob`”的最小链路落进仓库，当前代码中也已经存在 `RawJob` 与 `JobSource` 的关联模型、`fetch_status` / `parse_status` 状态字段，以及 `snapshot_text`、`raw_payload` 等原始信息字段。

但从本 issue 的目标看，系统还没有把“原始职位存储”真正收束成一个完整、可运营查看、可供后续标准职位追溯的稳定能力，当前主要缺口有三类：

1. `RawJob` 的字段虽然大体存在，但还没有针对本 issue 明确锁定“哪些字段是必须保留的审计字段、哪些字段只属于抓取实现细节”。
2. 现有采集逻辑把 `RawJob` 写入封装在 `backend/app/jobs/crawling.py` 内部 helper 里，缺少一个可复用、可测试、可供后续 `ISS-007` / `ISS-008` / `ISS-013` 共用的 RawJob 查询与追溯服务边界。
3. 当前仓库尚未看到面向运营方的 `RawJob` 查询接口或原始文本摘要展示能力，因此“按来源查询 RawJob”和“运营方查看原始文本摘要”这两个验收标准还没有被落地。

如果不补齐 `ISS-006`，后续链路会出现明显断层：

1. `ISS-007` 和 `ISS-008` 会继续直接依赖零散的 `RawJob` 字段与内部写入逻辑，难以维护状态边界。
2. `ISS-010`、`ISS-012`、`ISS-013` 在做标准职位追溯、异常排查和运营查看时，缺少统一的 RawJob 读取与来源映射能力。
3. “标准职位可追溯到原始职位，原始职位可追溯到来源”这条审计链虽然在 schema 上部分存在，但在系统能力上仍不完整。

## 4. 用户或系统价值

1. 完整保留抓取到的原始职位信息，为后续解析、清洗、去重和审计提供稳定输入。
2. 让运营方能按来源查看原始职位与原始文本摘要，降低排查抓取异常和解析异常的成本。
3. 为标准职位到原始职位、原始职位到来源的追溯链路建立统一读写边界，避免后续 issue 各自复制实现。
4. 为未来把原始 HTML 快照迁移到对象存储预留演进空间，同时保证首期先用文本字段完成 MVP。

## 5. 范围内

1. 明确并锁定 `RawJob` 首期必须保留的原始字段：`raw_title`、`raw_company`、`raw_location`、`raw_description`、`raw_apply_method`、`source_url`、`fetched_at`。
2. 保留来源追溯字段：`source_id`，并确保可以稳定关联到 `JobSource`。
3. 保留原始快照摘要：首期使用 `snapshot_text` 或等价文本字段承载，不引入对象存储。
4. 保留并使用 `fetch_status`、`parse_status` 作为 `RawJob` 状态字段。
5. 提供按来源查询 `RawJob` 的后端能力，至少满足 service 层和 API 层的查询需要。
6. 提供面向运营查看的 `RawJob` 原始文本摘要输出能力。
7. 明确标准职位追溯到 `RawJob` 的读取路径，至少覆盖 `Job.primary_raw_job_id` 和既有 `JobRawJobLink` 的最小使用边界。
8. 为 `RawJob` 存储、按来源查询、追溯关系建立测试覆盖。

## 6. 范围外

1. 不实现 `ISS-007` 的 JD 解析逻辑本身，只为其提供可消费的 `RawJob` 输入和状态边界。
2. 不实现 `ISS-008` 的标准职位清洗、标准化与入库流程。
3. 不在本期引入对象存储保存完整 HTML 文件或二进制快照。
4. 不扩展运营后台完整页面交互；若需要页面承载，应只暴露本 issue 所需的最小数据接口，完整页面属于 `ISS-013`。
5. 不改变 `ISS-005` 的采集触发、队列和抓取策略边界，除非为复用 RawJob 存储能力所需的小范围重构。

## 7. 依赖与前置条件

1. `ISS-005` 已建立最小采集闭环，并在 `backend/app/jobs/crawling.py` 中执行 `RawJob` upsert。
2. `backend/app/models/jobs.py` 已定义：
   - `RawJob.source_id -> JobSource.id`
   - `RawJob.fetch_status`
   - `RawJob.parse_status`
   - `RawJob.snapshot_text`
   - `Job.primary_raw_job_id`
   - `JobRawJobLink`
3. `backend/tests/test_job_crawling_service.py` 已覆盖创建和更新 `RawJob` 的基础行为，可作为本 issue 回归测试的起点。
4. `backend/tests/fixtures/loader.py` 已存在 `RawJob` fixture 装载路径，后续可复用来补强追溯与查询验证。

## 8. 验收标准

1. 任一标准职位可以追溯到 `RawJob`。
2. `RawJob` 可以追溯到 `JobSource`。
3. 运营方可查看 `RawJob` 原始文本摘要。
4. 系统支持按来源查询 `RawJob`。
5. `RawJob` 保留原始职位标题、公司、地点、描述、投递方式、来源 URL 和采集时间。
6. `RawJob` 具备可读的 `fetch_status` 和 `parse_status`。

## 9. 风险与开放问题

1. 当前 `RawJob` 模型已经覆盖大部分 issue 字段，技术设计需要先判断本 issue 是“补 schema 缺口”还是“补服务/API/追溯边界”，避免重复改表。
2. `ISS-005` 的 RawJob upsert 逻辑仍内嵌在 `crawling.py`，如果本 issue 不收口成独立服务，后续解析、运营查询和追溯逻辑会继续分散。
3. “运营方可查看 RawJob 原始文本摘要”首期更适合落在 dev/operator API 还是直接落页面，需要结合 `ISS-013` 边界谨慎控制范围。
4. 标准职位到 `RawJob` 的追溯在 schema 上有两条路径：`Job.primary_raw_job_id` 与 `JobRawJobLink`。技术设计需要明确首期最小可用方案，避免后续实现口径不一致。
5. `snapshot_text` 目前看更像纯文本摘要，而不是完整 HTML。技术设计需要明确“摘要”的长度、脱敏边界和展示策略。
6. 如果当前数据库迁移已经包含这些字段，本 issue 可能更需要补索引、查询接口和测试，而不是再次改迁移；需要以现有 migration 为准确认影响面。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. `RawJob` 存储职责是否要从 `backend/app/jobs/crawling.py` 提炼到独立 service helper。
2. 按来源查询 `RawJob` 的 service、schema 和 API 边界放在哪个模块最合适。
3. `Job -> RawJob -> JobSource` 的首期追溯路径如何定义，哪些字段必须随查询返回。
4. 运营查看原始文本摘要时返回什么字段、是否需要分页、是否需要隐藏 `raw_payload` 等实现细节。
5. 本 issue 是否需要数据库迁移，还是仅做服务层/API/测试补齐。
