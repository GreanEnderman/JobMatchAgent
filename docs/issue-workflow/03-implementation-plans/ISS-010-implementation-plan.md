# ISS-010 Implementation Plan：实现职位去重与多来源映射

## 1. Issue 信息

- Issue ID: `ISS-010`
- 标题: 实现职位去重与多来源映射
- 设计输入:
  - `docs/issue-workflow/01-issue-briefs/ISS-010-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-010-technical-design.md`

## 2. 计划目标

在不重做现有抓取与标准化主链路的前提下，为 `Job` 主数据补齐：

1. 规则判重
2. primary / duplicate 关系维护
3. primary job 多来源映射
4. 重复原因可查询
5. 人工修正入口
6. 推荐候选与主列表默认去重展示

## 3. 可能变更文件 / 模块

### 3.1 数据模型与导出

- `backend/app/models/jobs.py`
- `backend/app/models/__init__.py`

### 3.2 迁移

- 新增 `backend/migrations/versions/0005_add_job_deduplication_schema.py`
- `backend/tests/test_migrations.py`

### 3.3 去重服务与标准化接入

- 新增 `backend/app/jobs/deduplication.py`
- `backend/app/jobs/standardization.py`

### 3.4 查询与 API

- `backend/app/jobs/job_queries.py`
- `backend/app/jobs/router.py`

### 3.5 测试

- `backend/tests/test_models_metadata.py`
- 新增 `backend/tests/test_job_deduplication_service.py`
- 新增 `backend/tests/test_job_deduplication_api.py`
- `backend/tests/test_recommendation_candidate_filter.py`
- `backend/tests/test_pilot_dataset_integration.py`

必要时可补：

- `backend/tests/fixtures/loader.py`
- `backend/tests/fixtures/datasets/jobs.json`
- `backend/tests/fixtures/datasets/raw_jobs.json`

## 4. 构建顺序

按以下顺序实施，减少中间状态不一致：

1. 先做 migration 与 SQLAlchemy model。
2. 再做 dedup service 与 primary / duplicate 写入逻辑。
3. 再把 dedup 接到 `standardize_raw_job()`。
4. 然后改 `job_queries.py` 与 `router.py`。
5. 最后补测试与回归验证。

## 5. 数据迁移实施顺序

## 5.1 新增 schema

在 `0005_add_job_deduplication_schema.py` 中创建：

1. `job_source_mappings`
2. `job_duplicate_reviews`

迁移内容应包含：

1. 主键
2. 外键
3. 唯一约束
4. 查询索引
5. 审计关联字段

## 5.2 兼容现有数据

首期不强制为历史所有 `Job` 回填 duplicate 关系。

迁移阶段只做最小数据补齐：

1. 为每个已有 `jobs.primary_raw_job_id is not null` 的 job 创建一条初始 `job_source_mappings`
2. `is_primary_source=true`
3. `mapping_type="source"`

这样可以保证：

1. 新旧数据都能通过统一结构读取来源链接
2. 不需要在 migration 中做复杂全量判重

## 5.3 回填策略

历史 duplicate 数据如已存在：

1. 若 `duplicate_of_job_id is not null`，可选回填一条 `job_duplicate_reviews`
2. 但如果历史原因信息缺失，允许暂不回填 review，只保证 mapping 存在

建议实现选择：

1. migration 中只做 source mapping 回填
2. duplicate review 交由后续脚本或服务重算，避免迁移过重

## 6. 模型实施顺序

## 6.1 `jobs.py`

新增模型：

1. `JobSourceMapping`
2. `JobDuplicateReview`

补充 `Job` 关系：

1. `source_mappings`
2. `duplicate_parent`
3. `duplicate_children`
4. `primary_duplicate_reviews`
5. `duplicate_reviews`

补充 `RawJob` 关系：

1. `source_mappings`

模型实现要求：

1. 关系命名要和现有风格一致
2. 不删除 `JobRawJobLink`
3. 保持 `Base.metadata` 注册完整

## 6.2 `models/__init__.py`

导出新增模型，确保：

1. 元数据注册测试能识别新表
2. 其他模块可直接从 `app.models` 导入

## 7. 去重服务实施顺序

## 7.1 新增 `deduplication.py`

按以下顺序实现：

1. 文本归一化辅助函数
2. 标题归一化函数
3. 描述相似度函数
4. 规则打分函数
5. 候选集查询函数
6. primary 选择函数
7. source mapping 维护函数
8. review 写入函数
9. 人工覆盖函数

建议内部结构：

1. `DedupMatchSignals`
2. `DedupDecision`
3. `DedupResult`

首期尽量用 `dataclass` 或小型 helper，避免过度抽象。

## 7.2 候选集查询

实现要点：

1. 只查询非 duplicate 的候选 primary jobs
2. 优先按 `company_name` 和 `city` 收窄
3. 对 description 相似度计算放在 Python 层完成

查询策略建议：

1. 先按 `company_name` 精确匹配查一批
2. 若无结果，再按 `title` 归一化候选补充
3. 保持候选集合小而可解释

## 7.3 合并与写入规则

系统判定 duplicate 后，按顺序执行：

1. 确认 primary / duplicate 方向
2. 更新 duplicate job 的 `duplicate_of_job_id`
3. 更新 duplicate job 的 `quality_status=duplicate`
4. 为 duplicate 的 `RawJob` 创建 / 更新 `job_source_mappings`
5. 为该 pair 创建 active `job_duplicate_reviews`
6. 如果旧 active review 存在，标记 superseded

## 7.4 人工覆盖规则

实现 `override_duplicate_decision()` 时：

1. 支持“标记 duplicate”
2. 支持“取消 duplicate”
3. 支持“更换 primary”

每种操作都必须：

1. 写 `job_duplicate_reviews`
2. 写 `ReviewAuditLog`
3. 保证事务一致性

## 8. 标准化链路接入顺序

## 8.1 接入 `standardization.py`

在 `standardize_raw_job()` 中加入：

1. `_ensure_job_raw_job_link()` 后
2. `_ensure_job_source_mapping()` 前或同时补上
3. 调用 `deduplicate_job()`

建议顺序：

1. upsert `Job`
2. ensure `JobRawJobLink`
3. ensure initial `JobSourceMapping`
4. run dedup
5. `session.flush()`

## 8.2 幂等要求

重复执行同一 `raw_job_id` 标准化时：

1. 不重复创建 mapping
2. 不重复创建多个 active review
3. 不应翻转已有人工指定 primary

## 9. 查询层实施顺序

## 9.1 `job_queries.py`

先改 `list_jobs()`：

1. 新增 `include_duplicates: bool = False`
2. 默认 `where Job.duplicate_of_job_id is null`
3. 若显式查 `quality_status=duplicate`，允许返回 duplicate

再改 `get_job()`：

1. 预加载 `company`
2. 预加载 `source_mappings`
3. 预加载 duplicate review
4. 必要时预加载 primary job 简要关系

## 9.2 兼容现有调用

已有调用方不传 `include_duplicates` 时应保持“更干净的默认结果”，这属于本 issue 预期行为变化。

风险控制：

1. 把这个变更写进测试
2. 确保需要看全部职位的运营接口可以显式打开 `include_duplicates`

## 10. API 实施顺序

## 10.1 扩展响应模型

在 `router.py` 中先扩展：

1. `JobSourceMappingResponse`
2. `JobDuplicateReviewResponse`
3. `JobDedupOverrideRequest`

然后扩展 `JobDetailResponse`：

1. `duplicate_of_job_id`
2. `is_duplicate`
3. `source_mappings`
4. `duplicate_reasons`
5. `manual_review_status`

## 10.2 新增接口

建议实现顺序：

1. `GET /dev/jobs/{job_id}/sources`
2. `GET /dev/jobs/{job_id}/duplicate-reviews`
3. `POST /dev/jobs/{job_id}/dedup/override`

如当前仓库还没有完善后台鉴权，可先沿用 dev 接口风格，重点把服务边界稳定下来。

## 10.3 序列化策略

API 层不要重新拼业务规则，统一调用 service/query 输出。

返回重点：

1. primary job 的多个来源 URL
2. duplicate reason 摘要
3. 是否人工覆盖

## 11. 测试实施顺序

## 11.1 元数据与迁移测试

先改：

1. `test_models_metadata.py`
2. `test_migrations.py`

新增断言：

1. 新表已注册
2. 新外键存在
3. `0005_add_job_deduplication_schema.py` 存在
4. migration 文件包含两张新表与关键约束名

## 11.2 服务测试

新增 `test_job_deduplication_service.py`，优先覆盖：

1. 规则命中后生成 duplicate review
2. primary 聚合多个 source mapping
3. duplicate job 被标记 `duplicate_of_job_id`
4. 人工取消 duplicate 后状态恢复
5. 更换 primary 后 mapping 与子 duplicate 都迁移

## 11.3 API 测试

新增 `test_job_deduplication_api.py`，覆盖：

1. 详情接口能返回重复原因
2. sources 接口能返回多个来源链接
3. override 接口能成功写入人工修正

## 11.4 推荐回归

更新 `test_recommendation_candidate_filter.py`：

1. 确认 duplicate job 仍被排除
2. 如新增 canonical 读取路径，保持原行为不退化

## 11.5 fixture / integration 回归

必要时更新 `pilot_dataset`：

1. 为 primary job 增加多来源映射
2. 为 duplicate job 增加 review 样本

更新 `test_pilot_dataset_integration.py`：

1. 断言 primary source mappings 数量
2. 断言 duplicate relationship 与 review 可读

## 12. 手工验证路径

实现完成后，按以下顺序验证：

1. 跑 migration 相关测试，确认 `0005` 文件与元数据一致。
2. 跑模型与 dedup service 测试，确认判重、mapping、人工覆盖通过。
3. 跑 API 测试，确认 sources / duplicate reviews / override 正常。
4. 跑推荐候选回归测试，确认 duplicate 不进入候选集。

建议最少执行：

1. `pytest backend/tests/test_migrations.py`
2. `pytest backend/tests/test_models_metadata.py`
3. `pytest backend/tests/test_job_deduplication_service.py`
4. `pytest backend/tests/test_job_deduplication_api.py`
5. `pytest backend/tests/test_recommendation_candidate_filter.py`

如时间允许，再补：

1. `pytest backend/tests/test_pilot_dataset_integration.py`

## 13. 风险与约束

1. `JobRawJobLink` 与 `job_source_mappings` 双写期间最容易漂移，实施时必须把读取真相源固定为 `job_source_mappings`。
2. primary 变更是最高风险分支，必须靠事务与测试兜住。
3. 默认列表过滤 duplicate 会改变已有 `/dev/jobs` 返回结果，需要测试锁定，避免被误认为回归。
4. 首期规则去重应宁可保守，不要为了覆盖率牺牲误判成本。

## 14. 完成定义

满足以下条件即可视为本 issue 实现完成：

1. 两条同公司、同岗位、同城市、描述高相似职位会在 service 层被标记为 duplicate。
2. primary job 可通过接口或查询读取多个来源链接。
3. `list_jobs()` 默认不返回 duplicate job。
4. 推荐候选测试确认 duplicate 不进入候选集合。
5. 运营接口能查看 duplicate reasons，并支持最小人工修正。
6. migration、模型、服务、API、推荐回归测试通过。
