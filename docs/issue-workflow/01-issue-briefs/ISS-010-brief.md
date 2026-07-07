# ISS-010 实现职位去重与多来源映射

## 1. Issue ID 与标题

- Issue ID: `ISS-010`
- 标题: 实现职位去重与多来源映射

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/issue-workflow/01-issue-briefs/ISS-008-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-008-technical-design.md`
- `docs/issue-workflow/03-implementation-plans/ISS-008-implementation-plan.md`
- `backend/app/models/jobs.py`
- `backend/app/jobs/standardization.py`
- `backend/app/recommendations/candidates.py`
- `backend/tests/test_recommendation_candidate_filter.py`
- `backend/tests/test_pilot_dataset_integration.py`

## 3. 问题陈述

当前仓库已经具备以下基础：

- `Job` 模型已有 `duplicate_of_job_id` 字段，可表达 duplicate job 指向 primary job 的关系。
- `JobRawJobLink` 已能表达职位与原始抓取记录 `RawJob` 的关联。
- 推荐候选过滤已在 `backend/app/recommendations/candidates.py` 中排除 `status == duplicate` 或 `duplicate_of_job_id is not None` 的职位。

但现阶段仍缺少完整的去重与多来源映射闭环：

- `backend/app/jobs/standardization.py` 只会把每个 `RawJob` 标准化成一个 `Job`，不会主动判断跨来源重复。
- 主职位与重复职位之间缺少“为什么被判重”的结构化记录，运营侧无法查看去重依据。
- 主职位虽然能通过 `JobRawJobLink` 关联多个 `RawJob`，但当前没有明确的“多来源主映射”规则与查询出口。
- 人工修正去重结果的入口尚未定义，无法覆盖规则误判或漏判场景。

结果是同一职位可能在学生职位列表、推荐候选集合构建前的主数据中重复存在，增加展示噪音，也削弱后续推荐与审计的稳定性。

## 4. 用户 / 系统价值

- 对学生端：减少同一职位重复出现，提升浏览与投递体验。
- 对推荐系统：降低重复职位进入候选集合与排序链路的概率，避免重复推荐。
- 对运营侧：保留多来源证据链与判重原因，便于审计、纠错与后续优化规则。
- 对后续能力：为 embedding 相似度增强预留稳定的数据结构与人工反馈闭环。

## 5. In Scope

- 基于公司、职位名称、地点、描述、来源 URL 设计首版规则相似度去重。
- 在现有 `Job` / `RawJob` 关系上补充 `job_source_mapping` 或等价关联结构，表达 primary job 对多个来源记录的映射。
- 在标准化或标准化后处理阶段建立 duplicate 判定，并写入 primary / duplicate 关系。
- 确保 duplicate job 不进入主列表重复展示，也不进入推荐候选集合。
- 记录去重原因，供运营方查看。
- 提供人工修正去重结果的最小能力边界，包括手工指定 primary、取消误判、保留原因审计。

## 6. Out Of Scope

- 引入 embedding 相似度、向量库或 AI 判重作为本 issue 的必做项。
- 重做整条抓取、解析、清洗链路。
- 设计复杂的运营后台完整页面；如仓库当前仅支持 API，可先交付可被前端接入的接口与数据结构。
- 处理“公司主体别名归一”“跨城市同岗位复用 JD 模板”等高阶实体消歧问题。
- 修改推荐排序逻辑本身；本 issue 只保证候选集合不含重复职位。

## 7. 依赖

- `ISS-008`：职位清洗与标准化，提供 `RawJob`、`NormalizedJob`、`Job`、`duplicate_of_job_id`、`JobRawJobLink` 等基础模型与标准化入口。

## 8. 验收标准

1. 两条同公司、同岗位、同城市、描述高度相似的职位会被标记为重复。
2. 主职位保留多个来源链接。
3. 推荐候选集合不包含重复职位。
4. 运营方可以查看重复原因。

补充解释：

- “主职位保留多个来源链接”应落到可查询的数据结构，而不是仅保留某一个 `primary_raw_job_id`。
- “查看重复原因”至少应包含命中的字段与规则摘要，例如 `same_company`, `same_title`, `same_city`, `description_similarity_high`, `same_source_url` 等。

## 9. 风险与开放问题

- 规则相似度阈值过严会漏判，过松会误判，尤其在“同公司同岗位批量招聘不同城市”场景中需要额外约束。
- 当前 `Job` 已有 `duplicate_of_job_id`，但尚未有与“判重原因”“人工覆盖状态”强绑定的数据表，设计时需避免把审计信息塞进难查询的 `metadata`。
- 现有推荐候选过滤已排除 duplicate job，但主列表 API 是否默认排除 duplicate 仍需在 Step 2 明确。
- 人工修正如果直接改 `duplicate_of_job_id`，还需要同步维护主职位来源映射与审计记录，否则会出现关系漂移。
- 若后续引入 embedding，相似度结果应作为增强信号而非直接替代人工可解释规则。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

- 去重关联表与人工覆盖表的结构设计。
- 去重执行时机：标准化同步执行，还是独立后处理服务执行。
- primary 选取规则、幂等更新策略、失败恢复路径。
- 主列表 / 推荐候选 / 运营查看接口各自读取哪一层数据。
