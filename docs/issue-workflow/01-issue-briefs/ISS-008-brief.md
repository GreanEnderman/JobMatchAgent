# ISS-008 Issue Brief：实现职位清洗与标准化

## 1. Issue 信息

- Issue ID：`ISS-008`
- 标题：实现职位清洗与标准化
- 类型：Data pipeline / foundation model
- 模块：`M06` JD 解析与标准职位入库
- MVP 阶段：MVP 1
- 优先级：P0
- 依赖：`ISS-007`

## 2. 来源参考

- `docs/base/Issues.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/issue-workflow/01-issue-briefs/ISS-007-brief.md`
- `docs/issue-workflow/02-technical-designs/ISS-007-technical-design.md`
- `docs/issue-workflow/03-implementation-plans/ISS-007-implementation-plan.md`
- `backend/app/models/enums.py`
- `backend/app/models/jobs.py`
- `backend/app/jobs/jd_parsing.py`
- `backend/app/jobs/cleaning.py`
- `backend/app/jobs/router.py`
- `backend/app/recommendations/candidates.py`

## 3. 问题陈述

当前仓库已经通过 `ISS-007` 建立了 `RawJob -> NormalizedJob` 的结构化解析中间层，能够把原始职位文本抽取为较稳定的字段集合，并记录 `parse_quality_status`、`missing_fields`、`low_confidence_fields` 等解析质量信息。

但系统仍缺少把这些解析结果进一步清洗、标准化并写入 `Job` 主表的闭环。具体表现为：

1. `NormalizedJob` 目前只是中间结果，还没有稳定映射到 `Job`。
2. `Job` 虽然已具备 `job_category`、`job_type`、`status`、`quality_status`、`city` 等核心字段，但尚未与 `NormalizedJob` 的标准化规则打通。
3. 现有 `backend/app/jobs/cleaning.py` 只覆盖了非常轻量的试点规则，尚未覆盖公司名、地点、薪资、岗位类别、技能标签、实习类型等完整首期范围。
4. 职位列表 API 当前只有 `JobSource`、`RawJob`、`target schools` 等开发态接口，缺少“已标准化职位可查询”的读接口。
5. 推荐候选过滤逻辑已经基于 `Job.quality_status` 和 `Job.status` 做过滤，但还缺少一条明确的数据写入链路，来保证“信息不完整职位可入库，但不得进入推荐候选集合”。

如果不完成 `ISS-008`，系统将停留在“采到 RawJob、解析出 NormalizedJob，但无法形成可筛选、可查询、可推荐控制的标准职位”的状态，后续职位列表展示、推荐生成和运营排查都会缺少统一主数据基础。

## 4. 用户或系统价值

1. 让每条 `RawJob` 都能沉淀为一条标准 `Job`，形成后续检索、筛选、推荐的统一主表。
2. 让城市、岗位类别、实习类型等关键维度进入受控字段，支撑职位列表 API 和后续前端筛选。
3. 让不完整或质量不足的职位保留入库价值，同时通过 `quality_status` 明确隔离，避免污染推荐候选集合。
4. 让职位清洗规则从“解析中间态”升级为“业务可消费标准态”，降低后续模块各自重复清洗的成本。

## 5. 范围内

1. 基于 `NormalizedJob` 结果生成或更新 `Job` 记录，满足“一条 `RawJob` 可生成一条标准职位”的首期约束。
2. 标准化公司名称，首期至少保证去除明显噪声、统一常见别名或保留稳定展示值。
3. 标准化城市和地点，至少产出可筛选的 `city`，并在可行时保留 `district` 或原始地点文本。
4. 标准化薪资范围，统一 `salary_min`、`salary_max`、`salary_text` 的落库规则。
5. 标准化岗位类别，采用受控枚举或受控常量集合维护首期类别：
   - `data_analyst`
   - `product_or_product_ops`
   - `content_new_media_user_ops`
   - `marketing`
   - `general_functions`
6. 标准化职位类型，至少覆盖 `internship`、`campus_fulltime`、`fulltime`、`other`。
7. 标准化技能标签，保证写入 `Job.skills` 的标签具备统一格式与基础去重。
8. 基于字段完整度与业务规则设置 `Job.quality_status`。
9. 信息不完整职位允许写入 `Job`，但必须被推荐候选过滤逻辑排除。
10. 提供职位列表查询接口，使已标准化职位可在 API 中按 `city`、`job_category`、`job_type` 等维度查询。

## 6. 范围外

1. 不实现复杂公司主数据治理，不在本期引入完整 `Company` 匹配、去重、合并后台。
2. 不处理多来源标准职位合并或“多条 `RawJob` 合并成一条 `Job`”的去重策略；首期按一对一落库。
3. 不实现向量召回、embedding、推荐重算批处理等后续推荐增强能力。
4. 不实现运营端异常职位处理台、人工纠错流或审核工作流；这些应由后续 issue 承接。
5. 不扩大岗位类别到完整职业 taxonomy；首期只覆盖需求指定的重点类别与必要兜底项。

## 7. 依赖与前置条件

1. `ISS-007` 已提供 `NormalizedJob` 中间结果、解析质量状态以及 `RawJob.parse_status` 的基础闭环。
2. `backend/app/models/jobs.py` 已具备 `Job` 主表结构与 `RawJob` 关联字段 `primary_raw_job_id`。
3. `backend/app/models/enums.py` 已具备 `JobType`、`JobStatus`、`JobQualityStatus`，但岗位类别目前仍是字符串字段，技术设计需要明确其受控维护方式。
4. `backend/app/recommendations/candidates.py` 已根据 `Job.status` 和 `Job.quality_status` 排除不适合进入候选集的职位，可直接复用这一业务边界。
5. `backend/app/jobs/router.py` 当前尚未提供标准 `Job` 列表查询接口，本期需要补齐最小可用读接口。

## 8. 验收标准

1. 一条 `RawJob` 可生成一条标准职位。
2. 城市、岗位类型、实习类型可用于筛选。
3. 信息不完整职位带 `quality_status`。
4. 已标准化职位可在职位列表 API 中查询。

## 9. 风险与开放问题

1. `Job.job_category` 当前是自由字符串字段，若只靠应用层常量约束，后续可能出现脏值；技术设计需要决定首期采用数据库枚举、校验函数还是受控常量集合加测试锁定。
2. `NormalizedJob` 与 `Job` 的字段含义并非完全一一对应，例如 `parse_quality_status` 不等于 `quality_status`；需要明确两套状态的映射边界，避免解析质量与业务质量混淆。
3. 公司名称标准化若过度依赖规则，可能误伤真实品牌名；首期应控制在低风险清洗范围，不应引入激进归并。
4. 地点和薪资文本来源较杂，若规则过宽可能生成错误筛选值；技术设计需要定义“可标准化时写结构化字段，否则保留原文并标记质量”的回退策略。
5. 技能标签标准化容易演变成大词表维护问题；首期需要限制在基础清洗、大小写统一、常见同义项合并和去重，不宜扩成完整技能知识库。
6. 职位列表 API 需要明确是开发态 `/dev` 路由先落地，还是直接建设可复用正式查询服务边界；技术设计应控制首期暴露面，避免顺手做成完整搜索系统。

## 10. 推荐下一步

进入 Step 2 Technical Design，重点明确：

1. `NormalizedJob -> Job` 的写入时机、幂等策略和更新策略。
2. 岗位类别、职位状态、质量状态分别采用哪种受控枚举或受控常量维护方式。
3. 公司名、城市、薪资、技能、职位类型的标准化规则与失败回退路径。
4. `parse_quality_status` 与 `quality_status` 的映射规则，以及哪些缺失字段会阻止进入推荐候选集合。
5. 职位列表 API 的最小查询面、过滤参数、返回字段和服务边界。
6. 测试策略如何覆盖标准化规则、入库幂等、推荐过滤和 API 查询。
