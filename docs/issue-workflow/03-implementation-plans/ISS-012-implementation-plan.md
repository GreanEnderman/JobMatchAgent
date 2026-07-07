# ISS-012 实现职位库列表、详情与基础筛选 API Implementation Plan

## 1. Issue 信息

- Issue ID: `ISS-012`
- 标题: 实现职位库列表、详情与基础筛选 API
- 设计输入:
  - `docs/issue-workflow/01-issue-briefs/ISS-012-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-012-technical-design.md`

## 2. 计划目标

在不新增数据库 schema、不引入新鉴权体系、也不提前实现全文搜索或前端页面的前提下，把当前仓库中已有的 `jobs` 查询能力收敛成一套可稳定消费的职位库 API 契约，完成以下目标：

1. 列表接口支持 `city`、`industry`、`job_category`、`job_type` 基础筛选。
2. 列表接口支持 `publish_time`、`deadline` 排序。
3. 列表接口默认隐藏已下架职位，并明确学生可见与通用职位库的差异边界。
4. 列表接口从纯数组升级为带分页元信息的响应对象。
5. 详情接口返回 `Job`、`Company`、`source summary` 的稳定结构。
6. 保持 `ISS-011` 状态过滤和现有推荐候选过滤语义不回退。

## 3. 可能变更文件 / 模块

### 3.1 查询层

1. `backend/app/jobs/job_queries.py`
2. `backend/app/jobs/__init__.py`

### 3.2 路由与响应模型

1. `backend/app/jobs/router.py`

### 3.3 测试

1. `backend/tests/test_job_queries.py`
2. `backend/tests/test_job_api.py`
3. 如有必要，新增 `backend/tests/test_job_library_api.py`

### 3.4 受影响但原则上不直接修改的模块

1. `backend/app/jobs/status_maintenance.py`
2. `backend/app/recommendations/candidates.py`

这些模块更多作为行为对照和回归验证对象，而不是本期主要编码面。

## 4. Build Order

建议按以下顺序实施，减少“响应模型改了但底层查询语义还没稳定”的返工：

1. 先改 `job_queries.py`，把过滤、排序、总数查询和学生可见规则稳定下来。
2. 再改 `router.py`，把新的查询参数和分页响应模型接上。
3. 然后收敛详情响应中的 `source summary` 结构。
4. 最后统一补测试，覆盖查询层、API 层和兼容风险。

原因：

1. 本期的真实核心是查询边界，不是路由装配。
2. 列表接口从数组改成分页对象会影响现有测试，必须等查询语义先稳定再统一处理。
3. 详情接口的 `source summary` 依赖 `get_job()` 的加载和序列化策略，宜在列表能力稳定后单独收口。

## 5. 查询层实施顺序

## 5.1 先扩展 `list_jobs()`

在 `backend/app/jobs/job_queries.py` 中先把通用职位库查询能力补齐。

新增或扩展参数：

1. `industry: str | None = None`
2. `sort_by: str = "publish_time"`
3. `sort_order: str = "desc"`
4. `only_active: bool = True`
5. 保留 `status`、`quality_status`、`include_duplicates`、`limit`、`offset`

实现要点：

1. 默认排除重复职位，除非 `include_duplicates=true`。
2. 默认 `only_active=true` 时，只返回 `recruiting` 和 `closing_soon`。
3. 若显式传入 `status`，则按指定状态过滤，不再额外强套 `only_active`。
4. 支持 `industry` 精确过滤。
5. 排序逻辑集中在查询层，不放在路由层手写判断。

## 5.2 再实现总数查询

为了支持分页对象，需要把 `list_jobs()` 从“只返回列表”升级成“返回 items + total”能力。

建议做法：

1. 新增一个分页结果 dataclass 或轻量 helper，例如 `JobQueryPageResult`
2. 或者新增平行函数，例如：
   - `list_jobs_page(...)`
   - `list_student_visible_jobs_page(...)`

优先建议：

1. 新增分页函数，而不是直接改变现有 `list_jobs()` 返回类型。

原因：

1. 当前仓库里 `list_jobs()` 已被 `router.py` 和测试直接消费。
2. 如果直接把返回值从 `list[Job]` 改成对象，改动面会扩大，也更容易误伤现有调用方。
3. 新增分页函数可以在本期平滑切换 router，内部再逐步把旧函数降为包装层或兼容层。

## 5.3 最后扩展 `list_student_visible_jobs()`

在学生可见查询上补齐与通用职位库一致的筛选和排序参数，但保持更严格的状态边界。

建议支持：

1. `city`
2. `industry`
3. `job_category`
4. `job_type`
5. `sort_by`
6. `sort_order`
7. `limit`
8. `offset`

固定规则：

1. 只返回 `recruiting` 和 `closing_soon`
2. 永远排除 duplicate
3. 不暴露 `status`、`quality_status`、`include_duplicates`、`only_active` 这类运维/调试参数

## 6. 排序实现顺序

## 6.1 先支持 `publish_time`

优先实现：

1. `sort_by=publish_time`
2. 空值回退到 `created_at`

原因：

1. 这是用户感知最强的默认排序路径。
2. 当前 `created_at desc` 已存在，最容易从现状平滑迁移。

## 6.2 再支持 `deadline`

实现时需要显式处理空值：

1. `deadline is null` 的记录统一排在最后
2. 不依赖 PostgreSQL 默认 `NULLS FIRST/LAST`

原因：

1. 数据库默认行为不够稳定，测试替身也不一定能模拟一致。
2. 如果不在实现里写清楚，前后端对“没有截止时间的职位应该排哪”会产生歧义。

## 6.3 保留 `created_at` 兼容排序

保留原因：

1. 兼容现有 dev 使用方式。
2. 作为 `publish_time` 为空时的稳定兜底。

## 7. 路由层实施顺序

## 7.1 先新增分页响应模型

在 `backend/app/jobs/router.py` 中新增：

1. `JobListPageResponse`
2. `JobSourceSummaryResponse`

建议结构：

```text
JobListPageResponse
- items
- total
- limit
- offset
- has_more
```

这样可以先把结构固定，再替换具体 endpoint 输出。

## 7.2 再改 `/dev/jobs`

调整点：

1. 新增 `industry`、`sort_by`、`sort_order`、`only_active`
2. 改为返回分页对象
3. 继续支持 `city`、`job_category`、`job_type`、`quality_status`、`status`、`include_duplicates`

实现要求：

1. 参数解释与技术设计保持一致
2. 不在路由层重复手写状态过滤逻辑
3. 只做参数接收、service/query 调用和序列化

## 7.3 再改 `/dev/student-visible-jobs`

调整点：

1. 补 `industry`、`job_category`、`job_type`、排序参数
2. 改为返回分页对象
3. 保持学生可见规则只在 query/service 内部实现

## 7.4 最后收敛 `/dev/jobs/{job_id}`

详情接口主要改两件事：

1. 从当前更偏调试的 `source_mappings` 表达中抽出 `source_summary`
2. 保持 `company` 缺失时依然返回 200

实现建议：

1. 保留内部对 `source_mappings` 的加载
2. 新增 `_serialize_job_source_summary(...)`
3. 在 `JobDetailResponse` 中把正式承诺字段收敛到 `source_summary`

是否保留旧字段策略：

1. 若当前测试和调用方未依赖 `source_mappings`，优先直接替换为 `source_summary`
2. 若已有依赖，短期可兼容保留内部字段，但只把 `source_summary` 作为本期正式约定

## 8. 测试实施顺序

## 8.1 先补查询层测试

优先更新 `backend/tests/test_job_queries.py`，锁住业务语义：

1. 按 `industry` 过滤
2. 按 `job_type` 过滤
3. `only_active=true` 只返回 `recruiting` 和 `closing_soon`
4. 显式 `status` 允许查看指定状态
5. 学生可见查询不会返回 `offline`、`closed`、`abnormal`
6. 排序参数能正确传递和生效

原因：

1. 先锁定查询层，后续 router 改动才有稳定依托。

## 8.2 再补 API 测试

更新 `backend/tests/test_job_api.py`：

1. `/dev/jobs` 从数组改为分页对象
2. `/dev/jobs` 透传 `industry`、`sort_by`、`sort_order`、`only_active`
3. `/dev/student-visible-jobs` 从数组改为分页对象
4. `/dev/jobs/{job_id}` 返回 `company`
5. `/dev/jobs/{job_id}` 返回 `source_summary`
6. `job_not_found` 仍返回 404

这里要特别注意：

1. 现有测试替身 `_job()` 和 `_job_detail()` 需要补齐 `industry`、`publish_time` 和来源摘要所需字段。

## 8.3 最后做回归验证

至少确认：

1. 现有 `ISS-011` 状态过滤相关测试仍然通过
2. 现有推荐候选过滤测试不受本期分页结构影响
3. `company` 序列化字段没有回退

## 9. Manual Verification Path

实现完成后建议按以下顺序手工验证：

1. 请求 `GET /dev/jobs`
   - 确认返回分页对象而不是纯数组
   - 默认不包含 `offline` / `closed` / `abnormal`
2. 请求 `GET /dev/jobs?industry=Internet&job_type=internship`
   - 确认筛选生效
3. 请求 `GET /dev/jobs?sort_by=deadline&sort_order=asc`
   - 确认截止时间排序生效
4. 请求 `GET /dev/student-visible-jobs`
   - 确认只看到学生可见职位
5. 请求 `GET /dev/jobs/{job_id}`
   - 确认返回 `company`
   - 确认返回 `source_summary`
   - 确认无公司时仍成功返回

## 10. 风险与约束

1. 最大兼容风险是列表响应从纯数组改成分页对象。这会直接影响现有 API 测试和潜在调用方，因此必须在同一轮实现里同步修改测试，避免出现半迁移状态。
2. 当前 `test_job_queries.py` 的 `_QuerySession` 是轻量替身，不一定能完整模拟复杂排序和空值处理；实现阶段如果测试替身阻碍验证，应优先让测试覆盖“参数是否构造正确”和“基础过滤行为”，复杂排序可用更接近真实 session 的测试补齐。
3. `job_category` 与 `job_type` 的产品语义容易被混用，编码时必须保持：
   - `job_category` = 岗位类别
   - `job_type` = 实习 / 全职等雇佣类型
4. `source_summary` 是本期对外契约，但底层仍依赖 `source_mappings`；实现时不要把去重审查等内部字段直接泄露成未来稳定接口的一部分。
5. 本期不修改数据库 schema，因此任何想通过新增字段解决的问题都应回到查询封装和响应模型设计，而不是临时扩表。

## 11. 完成定义

满足以下条件即可视为本 issue Implementation Plan 可进入编码：

1. `job_queries.py` 的查询扩展顺序和分页实现方式已经明确。
2. `/dev/jobs`、`/dev/student-visible-jobs`、`/dev/jobs/{job_id}` 的响应契约已经清晰可编码。
3. “已下架职位不展示”的规则在学生视图与通用职位库视图中的差异已经明确。
4. 测试改造顺序已覆盖分页结构变化、筛选参数变化和详情结构变化。
5. 下一步编码时可以按“查询层 -> 路由层 -> 详情序列化 -> 测试验证”的顺序直接实施，而无需再补充架构决策。
