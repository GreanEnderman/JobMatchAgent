# ISS-008 Implementation Plan：实现职位清洗与标准化

## 1. Issue 信息

- Issue ID：`ISS-008`
- 标题：实现职位清洗与标准化
- 依赖：`ISS-007`
- 计划依据：
  - `docs/issue-workflow/01-issue-briefs/ISS-008-brief.md`
  - `docs/issue-workflow/02-technical-designs/ISS-008-technical-design.md`

## 2. 实施目标

在不扩展到多来源去重、公司主数据治理、人工审核后台或正式搜索接口的前提下，完成从 `NormalizedJob` 到 `Job` 的首期标准化入库闭环，并补齐最小职位列表查询能力与推荐候选过滤约束。

最终要达成：

1. 单条 `RawJob` 在 `ISS-007` 解析成功后，可稳定生成或更新一条 `Job`
2. `Job` 的 `city`、`job_category`、`job_type` 可用于 API 查询
3. 信息不完整职位带 `quality_status=incomplete`
4. `quality_status=incomplete` 的职位不会进入推荐候选集合

## 3. 可能改动的文件 / 模块

### 3.1 模型与枚举

1. `backend/app/models/enums.py`
2. `backend/app/models/jobs.py`
3. `backend/app/models/__init__.py`

### 3.2 标准化服务

1. `backend/app/jobs/cleaning.py`
2. 新增 `backend/app/jobs/standardization.py`
3. 新增 `backend/app/jobs/job_queries.py`
4. 视导出方式需要，更新 `backend/app/jobs/__init__.py`

### 3.3 API

1. `backend/app/jobs/router.py`

### 3.4 推荐过滤

1. `backend/app/recommendations/candidates.py`

### 3.5 数据迁移

1. 新增 `backend/migrations/versions/0004_add_job_standardization_constraints.py`

### 3.6 测试

1. 新增 `backend/tests/test_job_standardization_service.py`
2. 新增 `backend/tests/test_job_queries.py`
3. 更新 `backend/tests/test_job_cleaning_rules.py`
4. 更新 `backend/tests/test_recommendation_candidate_filter.py`
5. 更新 `backend/tests/test_models_metadata.py`
6. 更新 `backend/tests/test_migrations.py`
7. 如有需要，更新 `backend/tests/fixtures/loader.py`

## 4. 构建顺序

## 4.1 第一阶段：先锁受控枚举与数据库约束

目标是先把 `Job` 主表需要承接的结构边界和幂等约束固定下来，再实现服务逻辑。

执行项：

1. 在 `enums.py` 新增 `JobCategory` 受控枚举
2. 在 `jobs.py` 为 `primary_raw_job_id` 增加唯一约束
3. 编写 `0004_add_job_standardization_constraints.py`
4. 补模型元数据测试和迁移测试

原因：

1. 服务层 upsert 逻辑依赖 `primary_raw_job_id` 唯一化语义
2. 先锁 schema，可避免后续实现时因字段边界不清反复调整

## 4.2 第二阶段：实现标准化纯规则层

目标是先完成不依赖 API 的核心标准化规则，并通过单元测试锁定输入输出。

执行项：

1. 在 `standardization.py` 定义标准化中间 dataclass 或 typed helper
2. 实现：
   - 公司名标准化
   - 地点标准化
   - 薪资标准化
   - 岗位类别映射
   - 职位类型映射
   - 技能标签标准化
   - `quality_status` / `status` 判定
3. 先为规则层补测试，不急于连 API

原因：

1. 这部分是确定性逻辑，最适合先通过测试锁住
2. 先把标准化规则跑通，可以降低后面服务编排和接口联调的复杂度

## 4.3 第三阶段：实现 `NormalizedJob -> Job` 的幂等入库服务

目标是把标准化规则串成真实入库闭环。

执行项：

1. 实现 `standardize_raw_job(...)` 或等价入口
2. 查询 `RawJob` 与关联 `NormalizedJob`
3. 校验 `RawJob.parse_status == parsed`
4. 依据 `primary_raw_job_id` 查找已有 `Job`
5. 插入或更新 `Job`
6. 确保 `JobRawJobLink` 存在 source link
7. 写入 `job_metadata` 审计信息

原因：

1. 核心验收标准是“可生成标准职位”，服务层是实际承载点
2. 幂等 upsert 必须先于 API 暴露完成

## 4.4 第四阶段：补齐查询服务与开发态职位列表 API

目标是让标准职位真正可查。

执行项：

1. 在 `job_queries.py` 实现列表查询函数
2. 在 `router.py` 新增 `GET /dev/jobs`
3. 增加响应模型与过滤参数
4. 补 API / 查询测试

原因：

1. 验收标准要求“已标准化职位可在职位列表 API 中查询”
2. 将查询逻辑独立成 service，可避免路由层过重

## 4.5 第五阶段：补齐推荐过滤与回归

目标是把“不完整职位可入库但不可推荐”真正落地。

执行项：

1. 在 `candidates.py` 将 `JobQualityStatus.INCOMPLETE` 加入候选排除逻辑
2. 补推荐过滤测试
3. 复跑相关 jobs / recommendation 回归测试

原因：

1. 这是本 issue 的关键业务边界
2. 如果最后再做，容易出现数据已入库但推荐仍放行的回归

## 5. 数据迁移顺序

## 5.1 迁移内容

`0004_add_job_standardization_constraints.py` 应包含：

1. `jobs.primary_raw_job_id` 唯一约束
2. 如需要，补充与标准化查询直接相关的索引调整

不应包含：

1. `NormalizedJob` 结构扩展
2. 公司模型大改
3. 多来源去重辅助表调整

## 5.2 迁移顺序

顺序建议：

1. 先改 ORM 模型
2. 再编写 `0004` migration
3. 更新 migration / metadata 测试
4. 最后实现依赖这些约束的 service 逻辑

注意：

1. 不修改 `0001`、`0002`、`0003`
2. 如 fixture 中已有多条 `Job` 共享同一 `primary_raw_job_id`，需先调整 fixture 才能保证未来约束语义一致

## 6. 服务实现顺序

## 6.1 `standardization.py`

建议先实现以下小函数，再实现总入口：

1. `normalize_company_name(...)`
2. `normalize_location(...)`
3. `normalize_salary(...)`
4. `normalize_job_category(...)`
5. `normalize_job_type(...)`
6. `normalize_skills(...)`
7. `derive_job_status(...)`
8. `derive_job_quality_status(...)`
9. `build_standard_job_payload(...)`
10. `upsert_standard_job_from_normalized_job(...)`

这样做的好处是：

1. 单元测试粒度清晰
2. 失败时更容易定位具体规则问题

## 6.2 `cleaning.py`

处理建议：

1. 仅保留当前 `RawJob` 轻量清洗函数和测试兼容面
2. 若有复用价值的地点 / 类型辅助函数，可谨慎抽出供 `standardization.py` 调用
3. 不把新的主流程继续堆到 `clean_raw_job()`

## 6.3 `job_queries.py`

建议按以下顺序实现：

1. 参数校验
2. 基础列表查询
3. `city` 过滤
4. `job_category` 过滤
5. `job_type` 过滤
6. `quality_status` / `status` 过滤
7. 排序与分页

## 6.4 `router.py`

建议新增：

1. `JobSummaryResponse`
2. `/dev/jobs` endpoint
3. 如确有必要，再补 `/dev/jobs/{job_id}`，但不作为首批必须项

## 7. 测试实现顺序

## 7.1 先补模型 / 迁移测试

锁定：

1. `jobs.primary_raw_job_id` 唯一约束存在
2. `JobCategory` 受控枚举存在
3. `0004` migration 文件存在且指向 `0003`

## 7.2 再补标准化规则测试

覆盖：

1. 标题、公司名、城市、描述完整时为 `normal`
2. 关键字段缺失时为 `incomplete`
3. 关闭职位标记为 `closed` + `expired`
4. 岗位类别映射到首期枚举
5. 技能标签去重与格式统一
6. 薪资异常回退

## 7.3 再补标准化入库服务测试

锁定：

1. 单条 `RawJob` 生成单条 `Job`
2. 再次执行时更新而非重复插入
3. 关联 `JobRawJobLink` 被创建
4. `job_metadata` 包含最小审计信息
5. `RawJob.parse_status != parsed` 时拒绝标准化

## 7.4 最后补 API 与推荐过滤测试

锁定：

1. `/dev/jobs` 能查到已标准化职位
2. 支持 `city` / `job_category` / `job_type` 筛选
3. `quality_status=incomplete` 的职位仍可查询
4. `quality_status=incomplete` 的职位不会进入推荐候选

## 8. 可能需要调整的测试夹具

重点检查：

1. `backend/tests/fixtures/datasets/jobs.json` 当前是否存在重复 `primary_raw_job_id`
2. `backend/tests/fixtures/loader.py` 是否需要补充 `job_metadata`、新枚举导入或标准化服务测试辅助构造
3. 是否需要新增 `NormalizedJob` fixture 构造方式，用于 service 测试不依赖真实解析调用

建议：

1. 若现有 `jobs.json` 中有多个 job 复用同一 `raw_job_key`，不要直接依赖它来验证新的唯一约束
2. 为 `standardization` 服务单测单独构造最小数据对象，避免牵动过多旧 fixture

## 9. 手动验证路径

代码完成后，手动验证顺序建议如下：

1. 跑 migration / metadata 测试，确认 `0004` 与 ORM 一致
2. 跑标准化规则与服务测试，确认 `NormalizedJob -> Job` 闭环成立
3. 跑 `/dev/jobs` API 测试，确认筛选生效
4. 跑推荐过滤测试，确认 `INCOMPLETE` 被排除
5. 如项目已有统一测试入口，再补跑相关 jobs / recommendations 回归集合

## 10. 风险与约束

1. 现有 fixture 数据里多个 `Job` 共用同一 `raw_job_key` 的模式，可能与新的唯一约束冲突；实现前需要优先确认测试策略。
2. `job_category` 仍是字符串列，因此必须通过统一 service 写入，避免未来旁路写入脏值。
3. 若把过多历史兼容逻辑塞进 `cleaning.py`，会再次模糊 `ISS-007` 与 `ISS-008` 的边界；实现时应坚持新主流程放在 `standardization.py`。
4. `/dev/jobs` 先是开发态查询面，输出字段和排序策略应克制，避免顺手做成完整搜索系统。
