# ISS-036 建立候选职位来源池数据模型与状态机 Implementation Plan

## 实现目标

在不改变现有 `JobSource -> RawJob -> Job` 正式链路的前提下，为自动发现来源建立独立的候选来源池基础能力，包括：

1. `DiscoveredSourceCandidate` 数据模型
2. 候选状态/验证状态枚举
3. URL canonicalization 与 domain extraction helper
4. 创建、查询、状态更新、绑定 `JobSource` 的 service 接口
5. 数据库迁移与单元测试

## 预计变更文件 / 模块

1. `backend/app/models/enums.py`
2. `backend/app/models/jobs.py`
3. `backend/app/models/__init__.py`
4. `backend/migrations/versions/0007_add_discovered_source_candidates_schema.py`
5. `backend/app/jobs/` 下新增候选来源 helper / service 模块
6. `backend/tests/test_models_metadata.py`
7. `backend/tests/test_migrations.py`
8. 新增候选来源 service / helper 测试文件

## 构建顺序

### 1. 先定义模型基础

先完成枚举、ORM 模型和模块导出：

1. 在 `backend/app/models/enums.py` 新增：
   - `DiscoveredSourceCandidateStatus`
   - `CandidateValidationStatus`
2. 在 `backend/app/models/jobs.py` 新增 `DiscoveredSourceCandidate`
3. 给 `JobSource` 增加反向 relationship
4. 在 `backend/app/models/__init__.py` 导出新模型

这样后续 migration、service、测试都可以基于稳定模型接口展开。

### 2. 再补 migration

新增 `0007_add_discovered_source_candidates_schema.py`：

1. 创建 `discovered_source_candidates` 表
2. 建立 `approved_job_source_id -> job_sources.id` 外键
3. 建立唯一约束、索引、检查约束
4. `downgrade()` 需要完整回滚索引和表

此步完成后，模型和数据库结构保持一致，后面的 service 不会建立在“未落地 schema”之上。

### 3. 再实现 helper

新增一个候选来源 URL/domain helper 模块，例如：

1. `backend/app/jobs/discovered_source_helpers.py`

先在这里封装：

1. `canonicalize_candidate_url(url: str) -> str`
2. `extract_candidate_domain(url: str) -> str`
3. 必要时增加轻量 query 清洗逻辑

先做 helper，再写 service，能避免把 URL 规范化逻辑散落到 service 和未来任务代码里。

### 4. 再实现 service

新增一个候选来源 service 模块，例如：

1. `backend/app/jobs/discovered_source_service.py`

第一版建议包含：

1. `DiscoveredSourceCandidateInput`
2. `DiscoveredSourceCandidateQuery`
3. `CandidateServiceError`
4. `create_or_get_discovered_source_candidate(...)`
5. `get_discovered_source_candidate(...)`
6. `list_discovered_source_candidates(...)`
7. `update_discovered_source_candidate_status(...)`
8. `mark_candidate_validation_result(...)`
9. `link_candidate_to_job_source(...)`

### 5. 最后补测试

测试实现顺序建议与代码顺序一致：

1. 模型元数据测试
2. migration 文件存在与内容测试
3. helper 单元测试
4. service 单元测试

这样失败信号会更容易定位。

## 数据迁移顺序

### 1. schema-only 迁移

`ISS-036` 的迁移只做 schema 变更，不做历史数据回填：

1. 新表 `discovered_source_candidates`
2. 新索引
3. 新唯一约束
4. 新检查约束

### 2. 不做旧数据迁移

原因：

1. 当前正式来源 `JobSource` 不应被回填为候选来源
2. 候选来源池是新边界，不存在必须迁移的旧业务数据
3. 避免把历史正式来源误解释为“待审核候选”

### 3. 约束生效时机

唯一约束和检查约束在建表时直接生效：

1. `url` 唯一
2. `confidence_score` 范围 0..100
3. `sample_job_count >= 0`

这能在最早层面阻止脏数据进入系统。

## API / Service 实现顺序

### 1. 创建接口优先

先实现 `create_or_get_discovered_source_candidate(...)`，因为：

1. `ISS-037` 最先消费的是“写入候选池”
2. 幂等创建是候选池最关键的行为

预期行为：

1. 先 canonicalize URL
2. 再提取 domain
3. 查重
4. 已存在时返回现有记录
5. 不存在时创建默认 `NEW` + `NOT_STARTED`

### 2. 查询接口第二

实现 `list_discovered_source_candidates(...)` 与 `get_discovered_source_candidate(...)`：

1. 支持按 `status`
2. 支持按 `domain`
3. 支持按 `source_type_guess`
4. 保留按 `confidence_score` 或 `validation_status` 扩展的空间

这是后续审核和验证流程的基础读路径。

### 3. 状态更新接口第三

实现显式状态流转校验：

1. `NEW -> VALIDATING`
2. `VALIDATING -> PENDING_REVIEW`
3. `VALIDATING -> REJECTED`
4. `PENDING_REVIEW -> APPROVED`
5. `PENDING_REVIEW -> REJECTED`
6. `APPROVED -> CONVERTED`
7. `APPROVED -> REJECTED`
8. `REJECTED -> VALIDATING`

在 service 层集中维护状态机，避免后续 issue 各自写一套判断。

### 4. 转正绑定接口最后

实现 `link_candidate_to_job_source(...)`：

1. 只允许在 `APPROVED` 状态下调用
2. 要求传入有效 `JobSource.id`
3. 写入 `approved_job_source_id`
4. 将状态置为 `CONVERTED`

这样能保证“批准”和“正式转正”两个动作边界清晰。

## 前端实现顺序

本 issue 无前端实现。

## 测试实现顺序

### 1. `test_models_metadata.py`

补充：

1. `discovered_source_candidates` 在 `CORE_TABLES` 中
2. 标准列存在
3. `approved_job_source_id -> job_sources.id` 外键存在

### 2. `test_migrations.py`

补充：

1. `0007_add_discovered_source_candidates_schema.py` 文件存在
2. `revision` / `down_revision` 正确
3. migration 文本包含：
   - `"discovered_source_candidates"`
   - `"approved_job_source_id"`
   - `"uq_discovered_source_candidates_url"`
   - 关键索引名

### 3. helper 测试

新增例如：

1. `backend/tests/test_discovered_source_helpers.py`

覆盖：

1. http/https URL canonicalization
2. query 参数排序或清理
3. domain extraction
4. 非法 URL 抛错

### 4. service 测试

新增例如：

1. `backend/tests/test_discovered_source_service.py`

覆盖：

1. 成功创建候选来源
2. 重复 URL 返回已有记录
3. 可按状态 / domain / source_type_guess 查询
4. 合法状态流转成功
5. 非法状态流转失败
6. `APPROVED -> CONVERTED` 需要有效 `JobSource`
7. `REJECTED -> VALIDATING` 可用于重试验证

## 手工验证路径

实现完成后按以下顺序验证：

1. 运行候选来源相关测试：
   - `pytest backend/tests/test_discovered_source_helpers.py backend/tests/test_discovered_source_service.py backend/tests/test_models_metadata.py backend/tests/test_migrations.py`
2. 如项目已有更完整后端测试入口，再运行与 jobs/models 相关的回归测试
3. 检查 migration 文件命名、`down_revision` 和约束名是否与现有风格一致
4. 检查没有改动现有 `JobSource` service 对外行为

## 风险与执行注意点

1. 不要复用 `SourceStatus` 表示候选池状态，否则会把正式来源运行状态和候选来源生命周期混在一起。
2. 不要在本 issue 中提前加入路由或审核页面，避免范围扩张。
3. 不要让 helper 依赖抓取器、解析器或任务队列，保持它可被 `ISS-037` 和 `ISS-038` 直接复用。
4. 不要在 migration 中引入数据回填，避免把正式来源误迁移成候选来源。
5. 若 `w3lib` 或 `tldextract` 尚未在项目依赖中声明，实现阶段需要先确认依赖入口与安装方式，但不在本计划里扩展到额外框架选型。
