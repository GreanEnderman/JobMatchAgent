# ISS-008 Technical Design：实现职位清洗与标准化

## 1. Issue 信息

- Issue ID：`ISS-008`
- 标题：实现职位清洗与标准化
- 依赖：`ISS-007`
- 已批准范围来源：
  - `docs/issue-workflow/01-issue-briefs/ISS-008-brief.md`
  - `docs/base/Issues.md`
  - `docs/base/PRD.md`
  - `docs/base/ModuleRequirements.md`
  - `backend/app/models/jobs.py`
  - `backend/app/jobs/cleaning.py`
  - `backend/app/jobs/jd_parsing.py`
  - `backend/app/jobs/router.py`
  - `backend/app/recommendations/candidates.py`

## 2. 已批准范围摘要

本 issue 的目标是把 `ISS-007` 产出的 `NormalizedJob` 中间结果进一步清洗、标准化并写入 `Job` 主表，使标准职位满足以下首期业务要求：

1. 一条 `RawJob` 可生成一条标准职位。
2. `city`、`job_category`、`job_type` 可作为职位列表筛选条件。
3. 信息不完整职位可入库，但必须带 `quality_status`，且不能进入推荐候选集合。
4. 已标准化职位可在职位列表 API 中查询。

本期不做多来源合并、复杂公司主数据治理、完整职业 taxonomy、人工审核后台或推荐重算，只完成标准化入库闭环、受控状态治理和最小可用查询面。

## 3. 设计决策摘要

本设计做以下核心决策：

1. **以 `NormalizedJob` 作为唯一输入，标准化后 upsert `Job`**，而不是重新从 `RawJob` 直接清洗入库。
2. **保持首期 `RawJob -> Job` 一对一映射**，通过 `Job.primary_raw_job_id` 唯一化约束实现幂等，暂不处理多源合并。
3. **岗位类别采用受控枚举风格常量集 + 应用层校验**，首期不新增数据库 enum，避免与已有 `String` 字段产生大范围迁移。
4. **职位类型继续复用 `JobType` enum**，并将 `NormalizedJob.job_type` 统一映射到该枚举。
5. **质量状态由系统规则计算，不直接信任 `NormalizedJob.parse_quality_status`**；解析质量只提供输入信号，最终入库质量由业务规则决定。
6. **信息不完整职位允许写入 `Job`，但统一标记为 `JobQualityStatus.INCOMPLETE`**，并在推荐候选过滤中显式排除。
7. **职位列表 API 首期落在现有 `backend/app/jobs/router.py` 的 `/dev/jobs` 查询面**，先提供稳定服务边界和筛选能力，不直接扩成完整正式搜索接口。

这样做的原因是：

1. `ISS-007` 已经把结构化抽取、字段缺失与低置信度判断沉淀在 `NormalizedJob`，`ISS-008` 更适合消费而不是重复解析。
2. `Job` 已是后续列表、推荐、学校定向关联的主表，首期最重要的是把这张表纳入受控生成链路。
3. 现有 `job_category` 字段是 `String`；如果此时强行改为数据库 enum，会引入迁移复杂度、fixture 调整和更广泛兼容成本，不符合 MVP 1 的轻量落地目标。
4. 当前推荐逻辑已依赖 `Job.status`、`Job.quality_status`，因此把“不完整职位不能推荐”落在 `Job` 层最稳定。

## 4. 受影响模块

### 4.1 后端模块

- `backend/app/models/enums.py`
- `backend/app/models/jobs.py`
- `backend/app/jobs/cleaning.py`
- 新增 `backend/app/jobs/standardization.py`
- 新增 `backend/app/jobs/job_queries.py`
- `backend/app/jobs/router.py`
- `backend/app/recommendations/candidates.py`
- `backend/tests/`

### 4.2 数据与迁移

- 新增 Alembic migration，用于补充 `jobs.primary_raw_job_id` 唯一约束与必要索引

### 4.3 后续消费模块

- `ISS-024` 职位列表页面
- 推荐候选过滤与后续推荐链路
- 运营异常职位排查能力

## 5. 数据模型设计

## 5.1 `Job` 作为标准职位主表

本期不新增新的标准职位表，继续使用现有 `Job` 作为唯一业务主表。`NormalizedJob` 的角色保持为解析中间层，标准化后的稳定结果写入 `Job`。

## 5.2 `Job.primary_raw_job_id` 增加唯一约束

为满足“一条 `RawJob` 可生成一条标准职位”与幂等 upsert，本期补充：

1. `jobs.primary_raw_job_id` 唯一约束
2. 保留现有索引 `ix_jobs_primary_raw_job_id`

约束语义：

1. 首期每条 `RawJob` 最多对应一条 `Job`
2. 同一 `RawJob` 重复执行标准化时，更新已有 `Job`，不重复插入
3. 后续若需要多来源合并，可在新 issue 中引入更复杂的 `JobRawJobLink` 主导模型，但不在本期展开

## 5.3 新增 `JobCategory` 受控常量枚举

首期新增受控岗位类别枚举，建议定义在 `backend/app/models/enums.py`：

```text
DATA_ANALYST = "data_analyst"
PRODUCT_OR_PRODUCT_OPS = "product_or_product_ops"
CONTENT_NEW_MEDIA_USER_OPS = "content_new_media_user_ops"
MARKETING = "marketing"
GENERAL_FUNCTIONS = "general_functions"
OTHER = "other"
```

说明：

1. `Job.job_category` 字段保持 `String(120)` 不变
2. 应用层写入前必须通过映射函数归一到上述受控值
3. API 返回值也只暴露受控值
4. 未命中首期分类时统一落为 `other`

## 5.4 `JobQualityStatus` 继续复用

本期不新增新的业务质量状态，继续使用：

```text
normal
incomplete
pending_review
duplicate
expired
source_abnormal
```

首期实际使用规则如下：

1. `normal`：字段完整且未命中关闭、重复、异常条件
2. `incomplete`：关键字段缺失或标准化失败但仍可保留
3. `expired`：职位已过截止时间或明确关闭
4. `duplicate`：仅在后续 issue 或已有人工数据构造中使用，本期不主动做去重识别
5. `source_abnormal`：来源异常导致文本质量明显不可用时保留给异常路径，首期可先少量使用

## 5.5 `JobStatus` 继续复用

状态规则：

1. 默认 `recruiting`
2. 截止时间已过时标记 `closed`
3. 明确出现关闭类信号时也标记 `closed`
4. 本期不主动生成 `pending_review`、`offline`、`abnormal`，除非标准化过程识别出明确异常分支

## 5.6 不修改 `NormalizedJob` schema

本期不修改 `NormalizedJob` 表结构，原因是：

1. `ISS-007` 已经覆盖标准化前所需字段
2. `ISS-008` 的主要工作是消费与映射，不应反向扩大解析中间层职责

## 6. 标准化规则设计

## 6.1 输入优先级

标准化服务仅读取以下输入，优先级从高到低：

1. `NormalizedJob` 已结构化字段
2. `NormalizedJob.source_snapshot`
3. 关联 `RawJob` 的原始文本字段

规则：

1. 首选 `NormalizedJob` 字段，避免重复解释原始文本
2. 只有在 `NormalizedJob` 字段缺失时，才用 `RawJob` 轻量兜底
3. 不重新触发 AI 解析

## 6.2 公司名称标准化

首期规则限定为低风险清洗：

1. 去首尾空白
2. 压缩连续空格
3. 统一中英文括号、破折号等明显噪声分隔
4. 去除结尾无意义招聘噪声词，例如“招聘中”“诚聘”“岗位直投”
5. 若结构化字段为空，则回退 `RawJob.raw_company`
6. 若仍为空，则记入 `missing_fields`

不在本期处理：

1. 企业工商主体匹配
2. 集团与子品牌合并
3. 公司别名大词库

## 6.3 地点与城市标准化

地点标准化输出三层结果：

1. `city`
2. `district`
3. 原始展示用文本继续保留到 `Job.job_metadata["location_text"]`

首期规则：

1. 优先使用 `NormalizedJob.city`、`NormalizedJob.district`
2. 若缺失，则从 `NormalizedJob.location_text` 或 `RawJob.raw_location` 做关键词映射
3. `CITY_HINTS` 扩展为受控映射表，至少覆盖测试数据和首期重点城市
4. `district` 仅在能可靠识别时写入，否则留空
5. 无法识别 `city` 时，职位仍可入库，但记为 `quality_status=incomplete`

## 6.4 薪资范围标准化

输出字段：

1. `salary_min`
2. `salary_max`
3. `salary_text`

规则：

1. 优先使用 `NormalizedJob.salary_min`、`salary_max`、`salary_text`
2. 若只有文本无结构化区间，则保留 `salary_text`，不强行推断数值
3. 若 `salary_min > salary_max`，判定为结构异常，清空数值区间，仅保留原文并记录质量问题
4. 本期不统一月薪、日薪、年薪换算，只保证字段语义不自相矛盾

## 6.5 岗位类别标准化

输入来源：

1. `NormalizedJob.job_category`
2. `NormalizedJob.title`
3. `NormalizedJob.description`
4. `NormalizedJob.requirements`

标准化策略：

1. 先做字符串归一化，小写化、去空白、常见连接符统一
2. 通过关键词映射到受控类别
3. 未命中则回退 `other`

首期重点映射示例：

1. `data analyst`、`data analysis`、`business analyst` -> `data_analyst`
2. `product manager`、`product ops`、`product operation` -> `product_or_product_ops`
3. `content`、`new media`、`user ops`、`community ops` -> `content_new_media_user_ops`
4. `marketing`、`growth marketing`、`brand marketing` -> `marketing`
5. `hr`、`finance`、`legal`、`admin`、`operation support` -> `general_functions`

## 6.6 职位类型标准化

统一写入 `JobType`：

1. `internship`
2. `campus_fulltime`
3. `fulltime`
4. `other`

规则：

1. 优先消费 `NormalizedJob.job_type`
2. 若为空，复用现有 `_infer_job_type()` 逻辑并扩充关键词
3. “实习”“intern”“internship” -> `internship`
4. “校招”“campus”“graduate program” -> `campus_fulltime`
5. “full time”“全职”“社招” -> `fulltime`
6. 无法识别 -> `other`

## 6.7 技能标签标准化

首期不引入独立技能词库，只做轻量标准化：

1. 输入必须来自 `NormalizedJob.skills`
2. 去空字符串
3. 去重，保持首次出现顺序
4. 常见大小写统一，例如 `sql -> SQL`、`python -> Python`
5. 常见同义项微归并，例如 `ms excel -> Excel`

标准化后写入 `Job.skills`。

## 6.8 字段完整度判定

首期关键字段定义为：

1. `title`
2. `company_name`
3. `description`
4. `city`
5. `job_category`
6. `job_type`

判定规则：

1. 任一关键字段缺失 -> `JobQualityStatus.INCOMPLETE`
2. 解析层已标记 `parse_quality_status=incomplete` 时，若标准化后仍无法补齐关键字段，也保持 `INCOMPLETE`
3. `salary_*`、`district`、`requirements`、`skills` 缺失不会单独导致 `INCOMPLETE`

## 7. 标准化服务与模块边界

## 7.1 模块拆分

建议拆成两个模块：

1. `backend/app/jobs/standardization.py`
2. `backend/app/jobs/job_queries.py`

职责：

### `standardization.py`

1. 定义标准化输入输出 dataclass
2. 实现公司、地点、薪资、类别、职位类型、技能的标准化函数
3. 实现 `upsert_standard_job_from_normalized_job(session, raw_job_id)` 或等价入口
4. 实现 `Job` 幂等更新策略

### `job_queries.py`

1. 实现标准职位列表查询
2. 封装筛选参数校验与 SQLAlchemy 查询
3. 服务 `router.py`，避免把查询逻辑塞进 API 层

## 7.2 清洗入口

建议新增统一入口：

```text
standardize_raw_job(session, raw_job_id: UUID, *, now: datetime) -> Job
```

执行顺序：

1. 加载 `RawJob`
2. 校验 `RawJob.parse_status == parsed`
3. 加载关联 `NormalizedJob`
4. 标准化字段
5. 计算 `status` 与 `quality_status`
6. 根据 `primary_raw_job_id` upsert `Job`
7. 确保 `JobRawJobLink` 至少存在一条 source link
8. `session.flush()`
9. 返回 `Job`

## 7.3 幂等更新策略

upsert 主键逻辑：

1. 先按 `Job.primary_raw_job_id == raw_job_id` 查询
2. 若存在，则更新现有 `Job`
3. 若不存在，则创建新 `Job`

更新策略：

1. 结构化字段始终用本次标准化结果覆盖
2. `job_metadata` 写入标准化辅助信息，例如：
   - `normalized_job_id`
   - `normalized_job_parse_quality_status`
   - `missing_fields`
   - `location_text`
   - `salary_normalization_notes`
3. 不在本期覆盖 `target_schools`
4. 若已有 `duplicate_of_job_id` 等人工治理字段，不应在本期被清空，除非本次逻辑明确负责它们

## 7.4 现有 `cleaning.py` 的处理方式

`backend/app/jobs/cleaning.py` 当前是试点级轻量实现。本期建议：

1. 保留原文件已有简单函数作为低层工具或兼容层
2. 不继续向 `clean_raw_job(raw_job)` 堆叠复杂业务逻辑
3. 将真正的 `NormalizedJob -> Job` 标准化闭环放入 `standardization.py`

原因：

1. 当前 `cleaning.py` 输入是 `RawJob`
2. `ISS-008` 的正式输入应当是 `NormalizedJob + RawJob`
3. 继续扩写原函数会让 `ISS-007` 与 `ISS-008` 边界混乱

## 8. API 设计

## 8.1 首期接口位置

首期直接在 `backend/app/jobs/router.py` 增加开发态标准职位列表接口：

```text
GET /dev/jobs
```

原因：

1. 当前仓库 jobs 相关开发接口已集中在此路由
2. 验收标准只要求“可在职位列表 API 中查询”，并未要求正式鉴权面
3. 先锁定服务与响应模型，再由后续 issue 提升到正式接口

## 8.2 查询参数

建议支持：

```text
city: str | None
job_category: str | None
job_type: JobType | None
quality_status: JobQualityStatus | None
status: JobStatus | None
limit: int = 50
offset: int = 0
```

规则：

1. `city` 精确匹配受控城市值
2. `job_category` 必须是受控类别值之一
3. `job_type`、`quality_status`、`status` 直接走 enum 解析
4. 默认按 `created_at desc` 排序

## 8.3 响应字段

建议响应模型 `JobSummaryResponse`：

```text
id
primary_raw_job_id
title
company_name
city
district
job_category
job_type
status
quality_status
salary_min
salary_max
salary_text
deadline
source_url
source_type
created_at
updated_at
```

本期不强制返回完整 `description`，避免列表接口过重；如需要可补 `/dev/jobs/{job_id}` 详情接口，但不作为首期验收硬要求。

## 9. 推荐候选过滤设计

当前 `evaluate_candidate_job()` 还未排除 `JobQualityStatus.INCOMPLETE`。为满足本 issue 约束，需补充：

1. `quality_status == incomplete` -> `job_unqualified`

更新后排除集合建议为：

```text
duplicate
expired
source_abnormal
incomplete
```

这样可以保证：

1. 不完整职位可入库
2. 不完整职位仍可在列表中被运营或开发看见
3. 不完整职位不会进入学生推荐候选集合

## 10. 错误处理

## 10.1 服务错误分类

建议新增：

```text
raw_job_not_found
raw_job_not_parsed
normalized_job_not_found
job_category_invalid
job_standardization_failed
job_query_invalid_filter
```

## 10.2 异常回退策略

1. 若 `RawJob` 不存在 -> 直接报错
2. 若 `RawJob.parse_status != parsed` -> 不允许标准化，直接报错
3. 若 `NormalizedJob` 缺失 -> 直接报错，暴露依赖断裂
4. 若局部字段标准化失败 -> 尽量保留其他字段并降级为 `quality_status=incomplete`
5. 若 `Job` 持久化失败 -> 回滚事务，不产生半成品

## 11. 可观测性与审计

本 issue 不是异步任务设计为主，因此不强制接入新的 `task_run` 类型；但建议在 `job_metadata` 中保留最小审计信息：

1. `normalized_job_id`
2. `normalized_job_parse_quality_status`
3. `normalized_job_parser_version`
4. `normalized_job_schema_version`
5. `standardization_version`
6. `missing_fields`

如后续要把标准化过程异步化，可在新 issue 中引入 `job_standardize` 任务类型。

## 12. 测试计划

## 12.1 模型与迁移测试

新增或更新测试以锁定：

1. `jobs.primary_raw_job_id` 唯一约束存在
2. `JobCategory` 受控值可被导入和使用
3. migration 包含唯一约束与必要索引

## 12.2 标准化规则测试

新增测试建议：

1. `NormalizedJob` 可成功转为 `Job`
2. 公司名称清洗会去除明显噪声
3. 城市和地区可标准化
4. 职位类型可映射为 `JobType`
5. 岗位类别命中首期枚举
6. 薪资区间异常时保留原文并降级质量
7. 关键字段缺失时 `quality_status=incomplete`
8. 重复执行标准化只更新一条 `Job`

## 12.3 API 测试

新增测试建议：

1. `GET /dev/jobs` 返回已标准化职位
2. 支持按 `city` 过滤
3. 支持按 `job_category` 过滤
4. 支持按 `job_type` 过滤
5. `quality_status` 可查询

## 12.4 推荐过滤测试

补充测试：

1. `quality_status=incomplete` 的职位不会进入推荐候选
2. `normal` 职位仍保持现有推荐行为

## 13. 实现清单

1. 在 `enums.py` 增加 `JobCategory` 受控枚举
2. 在 `jobs.py` 为 `primary_raw_job_id` 增加唯一约束
3. 新增 migration
4. 新增 `standardization.py`，实现标准化与 upsert
5. 新增 `job_queries.py`，实现列表查询
6. 在 `router.py` 增加 `/dev/jobs` 接口与响应模型
7. 在推荐过滤中排除 `INCOMPLETE`
8. 补齐模型、服务、API、推荐过滤测试

## 14. 剩余风险

1. 首期岗位类别仍是应用层受控值，数据库本身不会阻止脏数据从其他入口写入；需要用测试和统一服务入口约束。
2. 地点与类别规则初期将以关键词映射为主，覆盖率依赖样本质量，后续可能需要独立词表或配置化治理。
3. 当前 `/dev/jobs` 是开发态接口，未来正式对外时仍需补鉴权、分页与字段裁剪策略。
4. 多来源去重未纳入本期，因此同一真实职位来自不同来源时，后续仍可能产生多条标准职位。
