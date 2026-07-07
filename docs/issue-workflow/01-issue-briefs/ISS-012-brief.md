# ISS-012 实现职位库列表、详情与基础筛选 API Issue Brief

## 来源引用

- `docs/base/Issues.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`
- `docs/issue-workflow/01-issue-briefs/ISS-008-brief.md`
- `docs/issue-workflow/01-issue-briefs/ISS-011-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-009-technical-design.md`
- `docs/issue-workflow/02-technical-designs/ISS-011-technical-design.md`
- `backend/app/jobs/job_queries.py`
- `backend/app/jobs/router.py`
- `backend/tests/test_job_queries.py`
- `backend/tests/test_job_api.py`

## 问题说明

当前仓库已经具备职位库查询的部分基础能力，但还没有形成一个可作为后续学生工作台和运营后台共同依赖的“正式职位库查询 API”边界。

现状上，仓库里已经存在这些可复用基础：

1. `backend/app/jobs/job_queries.py` 已有 `list_jobs()`、`get_job()` 和 `list_student_visible_jobs()`，说明职位列表、详情和基础过滤并非从零开始。
2. `backend/app/jobs/router.py` 已暴露 `/dev/jobs`、`/dev/jobs/{job_id}` 和 `/dev/student-visible-jobs`，并且已有 `limit` / `offset` 分页参数。
3. `ISS-011` 已经补齐职位状态维护能力，`list_student_visible_jobs()` 当前也已经只展示 `recruiting` 和 `closing_soon`，说明“隐藏已下架职位”已有部分落地。
4. `JobDetailResponse` 已能返回 `Job`、`Company` 和 `source_mappings`，这为本 issue 要求的 `Job + Company + source summary` 提供了数据基础。

但从 `ISS-012` 的目标来看，当前实现仍有明显缺口：

1. 现有 `/dev/jobs` 更偏开发调试入口，还没有被明确收敛为 M09 模块的正式职位库检索契约。
2. 列表筛选目前只有 `city`、`job_category`、`job_type`、`quality_status`、`status`，缺少 issue 明确要求的 `industry` 和“实习 / 全职”统一语义说明。
3. 排序能力目前固定为 `created_at desc`，没有显式支持按 `publish_time`、`deadline` 排序。
4. 分页虽然已存在 `limit` / `offset`，但返回体还是纯数组，没有“分页元信息”约定，后续前端和后台消费时边界不够稳定。
5. 详情接口虽然已返回较多字段，但 `source summary` 仍然更接近完整 `source_mappings` 明细，尚未明确列表态与详情态各自需要暴露的来源信息粒度。
6. “不展示已下架职位”的规则目前只在 `student-visible` 查询里明确，尚未抽象为职位库查询模块统一约束，也没有明确运营后台默认是否也应隐藏 `offline` / `closed` / `abnormal`。

如果不完成本 issue，后续 `ISS-013` 运营页、`ISS-020` 候选筛选和未来学生职位工作台会继续依赖开发态接口或各自复制过滤逻辑，导致：

1. 职位筛选条件和排序规则在不同入口不一致。
2. 已下架职位可能在某些查询路径中再次暴露。
3. 前端调用方需要自行拼接公司信息、来源摘要和分页语义。
4. 后续推荐和展示模块难以共用一套稳定的职位库查询边界。

## 价值

1. 为学生工作台提供稳定的职位列表与详情读取入口，减少前端自行拼装字段。
2. 为运营后台提供统一的职位库浏览能力，避免为查询场景重复实现数据访问逻辑。
3. 把“可见职位”的过滤、排序和分页规则集中到 M09 模块，降低后续推荐与展示链路的分叉风险。
4. 明确 `Job`、`Company`、`source summary` 的返回契约，为后续学生工作台、运营页和推荐结果详情复用同一数据模型打基础。

## 范围内

1. 明确职位库列表 API 的正式查询边界与返回结构。
2. 明确职位详情 API 的正式返回结构，包括 `Job`、`Company` 和 `source summary`。
3. 支持按 `city`、`industry`、`job_type`、实习 / 全职进行筛选。
4. 支持按 `publish_time`、`deadline` 排序。
5. 统一“不展示已下架职位”的默认规则，至少覆盖学生可见职位库查询。
6. 保留分页能力，并补充稳定的分页契约定义。
7. 复用现有 `FastAPI`、`PostgreSQL`、SQLAlchemy 查询模式和已存在的状态维护能力。

## 范围外

1. 不在本 issue 中实现学生工作台页面或运营后台页面本身。
2. 不在本 issue 中实现推荐排序、推荐解释或个性化候选筛选逻辑。
3. 不重做 `ISS-008` 的标准化逻辑、`ISS-009` 的公司维护逻辑或 `ISS-011` 的状态维护逻辑，只复用它们的产出。
4. 不在本 issue 中引入全文搜索、关键词搜索、复杂聚合统计或高级筛选面板。
5. 不在本 issue 中扩展鉴权体系；若当前仍以 `/dev/*` 形式交付，可先以清晰的查询契约完成后端能力。

## 依赖

1. `ISS-008`
   - 提供标准化后的 `Job` 数据以及 `city`、`job_category`、`job_type` 等筛选基础字段。
2. `ISS-009`
   - 提供 `Company` 关联数据，支持职位详情返回公司基础信息。
3. `ISS-011`
   - 提供职位状态维护能力，确保 `offline`、`closed`、`abnormal` 等状态可用于列表过滤。

## 验收标准

1. 可查询职位列表。
2. 可查看职位详情。
3. 城市、岗位类型、实习类型筛选有效。
4. 已下架职位不出现在列表中。

补充验收解释：

1. “职位列表”不仅要能返回数组，还需要对调用方清楚表达分页和排序规则。
2. “职位详情”需要稳定返回 `Job`、`Company` 与来源摘要，而不是让调用方自行二次查询。
3. “实习类型筛选有效”需要在设计里明确是沿用 `job_type` 枚举，还是新增更贴近产品语义的查询参数映射。
4. “已下架职位不出现在列表中”至少应对学生可见职位库成立；运营后台是否默认隐藏、是否允许显式查看，需要在下一步设计中定清楚。

## 风险与未决问题

1. 当前仓库已经同时存在 `/dev/jobs` 和 `/dev/student-visible-jobs` 两条查询路径，Step 2 需要明确是收敛为一套正式 API，还是保留开发态与消费态双入口。
2. issue 文案要求按“城市、行业、岗位类型、实习 / 全职”筛选，但仓库当前字段既有 `industry` 又有 `job_category`、`job_type`，下一步需要明确产品语义和字段映射，避免把“岗位类型”混成两个概念。
3. 当前列表返回纯数组，若要补充总数、页码或下一页信息，可能需要调整响应模型，不宜在没有设计确认的情况下直接改现有返回体。
4. `source summary` 目前没有单独的响应模型定义；列表和详情是否使用同一摘要粒度，需要在技术设计中明确。
5. 排序字段若支持 `deadline`，需要明确空值处理策略，否则不同数据库实现和前端预期可能不一致。
6. “不展示已下架职位”与运营后台使用场景可能存在天然张力；如果运营也需要查看 `offline` 或 `abnormal` 职位，必须在 API 默认行为与显式覆盖参数之间做清晰区分。

## 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. 职位库列表 API 与职位详情 API 的正式路由、响应模型和分页结构。
2. `city`、`industry`、`job_type`、实习 / 全职筛选的字段映射与参数命名。
3. `publish_time`、`deadline` 排序的参数设计、默认排序和空值策略。
4. `source summary` 的最小返回字段集合，以及列表态和详情态是否共用。
5. “隐藏已下架职位”在学生视图、运营视图和开发调试视图中的统一规则与差异边界。
