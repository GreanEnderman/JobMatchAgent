# STUDENT-REAL-RECOMMENDATION Technical Design：实现画像、偏好和职位推荐真实功能

## 1. Issue 信息

- Issue ID: `STUDENT-REAL-RECOMMENDATION`
- 标题: 实现学生画像、求职偏好和职位推荐的真实功能闭环
- 设计输入: `docs/issue-workflow/01-issue-briefs/STUDENT-REAL-RECOMMENDATION-brief.md`
- 覆盖范围: `ISS-014` 到 `ISS-025` 的首版可用闭环

## 2. 已批准范围摘要

本设计目标是把现有学生端从静态 mock 推进到真实数据闭环：

1. 学生可以保存求职偏好。
2. 学生可以粘贴简历文本并生成待确认画像。
3. 学生确认画像后生成 `StudentProfile`。
4. 系统基于 `StudentPreference`、`StudentProfile` 和标准职位库生成 `Recommendation`。
5. 学生推荐列表和详情读取真实推荐结果。
6. 学生收藏、忽略、已投递会写入 `JobFeedback` 并影响列表展示。
7. 首期推荐所依赖的职位来源，优先限定为现有 ATS 来源中工作地点在中国的岗位。

正式前端主路由是 `frontend/app/match/*`，不是旧的 `frontend/app/student/*`。本后端设计的主要目标是为 `/match` 前端保留并落地真实数据能力；后端 API 当前可继续沿用 `/student/...` 资源命名作为学生域 API，但正式实施落点必须是根目录 `backend/`，不是 `v1.0/backend`，且实施计划和前端接入必须以 `/match` 页面为主线。

本期不实现完整正式登录、pgvector、复杂 ML 排序、站内提醒和企业定向推荐增强。
本期也不扩展中国本土招聘平台接入；岗位来源策略先聚焦于现有 ATS 来源中的中国岗位。

## 3. 当前代码基础判断

已具备：

1. 数据模型：
   - `StudentPreference`
   - `StudentProfile`
   - `Recommendation`
   - `JobFeedback`
   - `RecommendationRunLog`
2. 后端模块：
   - `backend/app/recommendations/candidates.py` 已有候选筛选基础。
   - `backend/app/jobs/job_queries.py` 已有学生可见职位查询入口。
   - `backend/app/tasks/service.py` 已有 `TaskRun` 和 `RecommendationRunLog` 写入能力。
3. 前端模块：
   - `frontend/app/match/*` 是正式前端主路由。
   - `frontend/app/match/data.ts` 当前承载 match 页面 mock 数据。
   - `frontend/tests/match-pages.test.mjs` 已覆盖 match 页面结构。
   - 前端已有 server component + server action 风格。
4. 测试基础：
   - `backend/tests/test_recommendation_candidate_filter.py`
   - `backend/tests/fixtures/datasets/students.json`
   - `backend/tests/fixtures/datasets/recommendation_cases.json`

需要补齐：

1. 学生端 router 和 service。
2. 简历提交/解析草稿承载。
3. 推荐评分、解释、入库和重算服务。
4. 推荐列表/详情/反馈 API。
5. 前端 API 适配和页面真实数据接入。

## 3.1 vendor/career-ops 复用边界与代码清单

本设计的关键技术实现不从零重写。项目内新增代码只承担 Python/FastAPI/SQLAlchemy 适配、数据持久化、权限边界、任务日志和前端 DTO 映射；推荐评分、标题匹配等核心逻辑必须以 `vendor/career-ops` 的现有代码或规范为来源。

文档标注约定：

1. `[VENDOR-CODE]`：直接迁移或等价移植 `vendor/career-ops` 中已有实现。
2. `[VENDOR-SPEC]`：按 `vendor/career-ops/_mine` 中的规范实现，不自行发明算法。
3. `[PROJECT-GLUE]`：本项目必须新增的后端胶水层，包括 ORM、API、任务日志、错误码和响应 DTO。

本 issue 必须复用/迁移的部分：

| 来源 | 复用方式 | 落点 |
| --- | --- | --- |
| `vendor/career-ops/_mine/05-rule-based-scoring-spec.md` | `[VENDOR-SPEC]` 作为推荐评分唯一规则来源，替换当前轻量自定义公式 | `backend/app/recommendations/scoring.py` |
| `vendor/career-ops/role-matcher.mjs` | `[VENDOR-CODE]` 等价移植 `roleTokens()`、`roleFuzzyMatch()`、停用词和 baseline token 规则 | `backend/app/recommendations/scoring.py` 或 `backend/app/jobs/role_matching.py` |

本 issue 不迁移、只保留边界的 vendor 部分：

| 来源 | 处理方式 | 原因 |
| --- | --- | --- |
| `vendor/career-ops/scan.mjs` | 仅作为后续职位发现/过滤 issue 的参考，不进入本次实施计划 | 当前目标是 `/match` 前端推荐闭环，不扩大到职位抓取重构 |
| `vendor/career-ops/providers/_types.js` | 仅作为后续 provider contract 参考 | 本次不重建 provider 层 |
| `vendor/career-ops/providers/_http.mjs` | 仅作为后续 provider HTTP helper 参考 | 本次不改职位抓取 HTTP 行为 |
| `vendor/career-ops/providers/*.mjs` | 后续独立 issue 再迁移 `detect/fetch` 逻辑 | 避免把 ATS 抓取迁移混入推荐闭环 |

只作为参考、不作为运行时代码迁移：

1. `vendor/career-ops/_mine/03-database-and-api-design.md`：参考独立后端的数据/API 形状；本项目在根目录 `backend/` 中重建 FastAPI + SQLAlchemy 后端，并按本设计收敛模型边界。
2. `vendor/career-ops/config/profile.example.yml`：参考候选人画像字段，不引入 YAML 文件存储。
3. `vendor/career-ops/DATA_CONTRACT.md`、`vendor/career-ops/docs/ARCHITECTURE.md`、`vendor/career-ops/docs/SCRIPTS.md`：参考字段含义和流程，不复制 CLI/文件流。

明确禁止迁移到产品后端：

1. `vendor/career-ops/modes/`、`batch/`、`dashboard/`、PDF/LaTeX 生成、模板、字体和报告输出。
2. `vendor/career-ops/data/*`、`reports/`、`output/` 等本地运行产物。
3. `scan.mjs` 中的 `appendToPipeline()`、`appendToScanHistory()`、`loadSeenUrls()` 文件状态流。产品状态必须写入数据库和 `TaskRun`/`RecommendationRunLog`。

## 4. 关键设计决策

### 4.1 首期学生身份策略

首期使用 dev student account 策略，不实现正式认证。

约定：

1. 后端学生端 API 使用路径参数或 query 参数 `student_account_id`。
2. 前端从 `NEXT_PUBLIC_STUDENT_ACCOUNT_ID` 读取当前学生。
3. 若未配置，学生端页面展示配置缺失状态，不静默使用随机学生。

理由：

1. 仓库当前 `/dev/accounts` 也是 dev 边界。
2. 正式认证会扩大 scope。
3. 该策略足以验证偏好、画像、推荐、反馈闭环。

后续接入正式登录时：

1. API 可保留 service 层函数。
2. router 从 session 中解析 `student_account_id`。
3. 前端移除环境变量读取。

### 4.2 简历解析首期只强制支持粘贴文本

首期不新增 PDF/DOCX 解析依赖。

实现策略：

1. `POST /student/resume-submissions/text` 支持粘贴文本。
2. 文件上传入口首期可保留 UI，但后端只支持记录 `file_metadata` 和返回 `unsupported_file_parser`，或延后到后续阶段。
3. 规则解析从文本中提取：
   - 技能
   - 教育背景关键词
   - 项目/经历粗分段
   - 低置信字段
4. 若未来启用 AI，作为 `resume_parse_mode=ai` 的可选分支，不影响规则路径。

理由：

1. `backend/pyproject.toml` 当前没有 PDF/DOCX 文本提取依赖。
2. AGENTS.md 工作协议要求不新增依赖，除非明确请求。
3. 粘贴文本足以验证画像与推荐闭环。

### 4.3 核对并使用 `ResumeSubmission` 模型承载解析草稿

当前代码已经存在 `ResumeSubmission` 模型；实施时应先核对现有模型和 migration 状态，而不是再新增一套平行模型。该模型用于承载解析草稿，避免把解析草稿塞进 `StudentProfile`。

新增表：`resume_submissions`

字段：

```text
id
student_account_id
source_type
file_name
file_size
raw_text
parse_status
parsed_payload
confirmed_payload
error_message
parser_version
created_at
updated_at
```

枚举建议：

```text
ResumeSubmissionSourceType
- pasted_text
- uploaded_file

ResumeParseStatus
- pending
- parsed
- failed
- confirmed
```

理由：

1. 解析草稿和最终画像生命周期不同。
2. `/student/profile/confirm` 需要读取最新待确认草稿。
3. 保留 `raw_text` 和 `parsed_payload` 便于排查解析结果。
4. 不污染 `StudentProfile` 的“已确认画像”语义。

### 4.4 推荐重算首期同步执行，保留任务日志

首期采用同步 service 执行推荐重算，不强制进入 RQ。

触发方式：

1. 保存偏好后调用 `mark_recommendations_stale_for_student()`，可选择立即同步重算。
2. 确认画像后默认同步调用 `recalculate_recommendations_for_student()`。
3. 单独提供 `POST /student/recommendations/recalculate` 便于手动触发。

日志策略：

1. 同步重算也创建 `TaskRun`，`task_type=recommendation_recalculate`。
2. 写入 `RecommendationRunLog`。
3. 未来改 RQ 时，复用同一个 service 函数。

理由：

1. 当前 `jobs.queue.py` 只定义了 job crawling 队列。
2. Redis/RQ 对本地验证不是永远可用。
3. 同步首版更容易完成端到端验收。

### 4.5 规则评分优先，解释完全结构化

首期不依赖 AI 生成解释。评分引擎必须按 `vendor/career-ops/_mine/05-rule-based-scoring-spec.md` 实现；项目内不得重新设计一套权重或等级规则。

版本策略：

1. 新 vendor 评分版本使用 `scoring_version="rules-vendor-v1"`。
2. `explanation_version="rules-vendor-v1"`。
3. 旧 `rules-v1` 推荐不原地覆盖；首次上线后新重算会生成 `rules-vendor-v1` 记录，并将同一学生旧 `rules-v1` active 推荐标记为 `stale`。
4. 若实施时决定复用 `rules-v1`，必须在实施计划中显式声明“覆盖旧评分且全量重算”，否则默认采用新版本号。

`score_candidate(profile, preference, job, now)` 是 `[VENDOR-SPEC]` 的 Python 适配层，输入映射为：

1. `CandidateForScoring`：由 `StudentProfile`、`StudentPreference` 和简历解析结果组装。
2. `JobForScoring`：由标准职位库中的 `Job`、`JobRequirement`、`JobSkill`、城市、薪资、工作类型等字段组装。
3. title/token 匹配：复用 `[VENDOR-CODE]` `vendor/career-ops/role-matcher.mjs` 的 `roleTokens()`、`roleFuzzyMatch()` 语义。

推荐总分采用 vendor 规则：

```text
finalNormalizedScore =
  titleFit * 0.20
  + targetRoleFit * 0.15
  + seniorityFit * 0.10
  + locationFit * 0.10
  + salaryFit * 0.10
  + skillsFit * 0.20
  + mustHaveCoverage * 0.10
  + proofPointFit * 0.05
  + penalties
```

存入本项目 `Recommendation.score` 时映射为：

```text
score = round(finalNormalizedScore * 100)
```

vendor 推荐带到本项目等级的映射：

```text
strong_apply >= 0.85 -> high_match
apply        >= 0.70 -> worth_trying
consider     >= 0.55 -> cautious
low_priority >= 0.35 -> cautious
reject        < 0.35 -> not_recommended
hardReject          -> not_recommended
```

解释结构也来自 vendor 输出，不另写自然语言生成算法：

1. `match_reasons`: 来自 `strengths`、`matchedSkills`、`proofPointFit`、`titleFit` 等结构化命中。
2. `missing_requirements`: 来自 `missingMustHaveSkills` 和 must-have gap。
3. `risk_warnings`: 来自 `risks`、`penalties`、`hardReject` 原因。
4. `suggested_action`: 由 vendor `recommendation` 和本项目等级映射生成。

画像缺失策略：

1. 推荐重算不因缺少 `StudentProfile` 失败；允许只基于 `StudentPreference` 生成保守推荐。
2. 缺少画像时，`CandidateForScoring.skills`、`proofPoints`、`recentTitles` 为空，相关维度按 vendor fallback 规则得分。
3. 响应解释必须包含“画像未确认，推荐解释偏保守”的 `risk_warnings`。
4. `profile_required` 只用于必须确认画像的接口，例如确认画像前读取确认页失败；不用于推荐重算。

### 4.6 首期岗位来源优先级：先抓 ATS 中工作地点在中国的岗位

首期岗位来源策略明确收敛为：优先使用现有 ATS 来源里工作地点在中国的岗位支撑 `/match` 推荐闭环，不先扩展中国本土招聘平台。

范围内：

1. 继续使用项目现有职位库和可见职位查询入口。
2. 现有或后续导入的职位数据中，优先保留来源于 `Greenhouse`、`Lever`、`Ashby`、`Workday`、`Workable`、`SmartRecruiters`、`Recruitee` 等 ATS 的岗位。
3. 对工作地点命中中国的岗位优先纳入首期可推荐集合。

中国地点判定首期按规则完成，至少覆盖：

1. 国家/地区：`China`、`PRC`、`Mainland China`、`中国`
2. 城市：`Beijing`、`Shanghai`、`Shenzhen`、`Guangzhou`、`Hangzhou`、`Hong Kong`、`北京`、`上海`、`深圳`、`广州`、`杭州`、`香港`
3. 远程但面向中国：例如 `Remote - China`、`China Remote`、`中国远程`

明确不在本期范围：

1. 直接接入 BOSS 直聘、智联招聘、猎聘、拉勾等中国本土招聘平台
2. 为中国本土平台单独开发新 provider
3. 为复杂中文行政区划建立完整地理知识库

落地要求：

1. 推荐服务只消费“学生可见且地点命中中国”的职位集合。
2. 若当前职位库中国岗位不足，优先补 ATS 来源导入与地点标准化，不先扩展推荐算法范围。
3. 实施计划必须把“中国地点识别规则”和“可推荐职位过滤”列为独立任务。

## 5. 数据模型变更

## 5.1 新增枚举

文件：`backend/app/models/enums.py`

新增：

```python
class ResumeSubmissionSourceType(str, Enum):
    PASTED_TEXT = "pasted_text"
    UPLOADED_FILE = "uploaded_file"


class ResumeParseStatus(str, Enum):
    PENDING = "pending"
    PARSED = "parsed"
    FAILED = "failed"
    CONFIRMED = "confirmed"
```

## 5.2 新增模型 `ResumeSubmission`

文件：`backend/app/models/students.py`

建议结构：

```python
class ResumeSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "resume_submissions"
    __table_args__ = (
        Index("ix_resume_submissions_student_account_id", "student_account_id"),
        Index("ix_resume_submissions_parse_status", "parse_status"),
        Index("ix_resume_submissions_created_at", "created_at"),
    )

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
    )
    source_type: Mapped[ResumeSubmissionSourceType] = mapped_column(...)
    file_name: Mapped[str | None] = mapped_column(String(255))
    file_size: Mapped[int | None] = mapped_column(Integer)
    raw_text: Mapped[str | None] = mapped_column(Text)
    parse_status: Mapped[ResumeParseStatus] = mapped_column(...)
    parsed_payload: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    confirmed_payload: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    parser_version: Mapped[str] = mapped_column(String(80), nullable=False)
```

Migration：

1. 新增 `0008_add_resume_submissions_schema.py`。
2. 同步更新 `backend/tests/test_models_metadata.py`。

## 5.3 现有模型使用方式

### `StudentPreference`

保留现有字段，但定义清晰映射：

1. `target_cities`: 页面“想去哪里”。
2. `target_industries`: 页面“目标行业”。
3. `target_job_types`: 页面“工作类型”，对应 `Job.job_type`。
4. `constraints`: 承载每周可实习天数、最早开始时间、备注、不想看的行业。
5. `preference_tags`: service 从偏好字段派生。
6. `company_preferences`: 承载创业团队、中型公司、大厂等偏好。

注意：

1. 页面“想做什么 / 核心岗位”不要塞进 `target_job_types`。
2. 建议写入 `constraints["target_directions"]` 或后续补字段。
3. 技术设计首期使用 `constraints.target_directions`，推荐时合并到 `StudentProfile.target_directions`。

### `StudentProfile`

保留现有字段：

1. `skills`
2. `internships`
3. `projects`
4. `certificates`
5. `languages`
6. `availability`
7. `target_directions`
8. `confirmed_fields`
9. `low_confidence_fields`
10. `profile_version`

确认画像时：

1. 合并 `ResumeSubmission.confirmed_payload`。
2. 合并 `StudentPreference.constraints.target_directions`。
3. `profile_version += 1`。

### `Recommendation`

保留现有字段。

Upsert 策略：

1. 唯一键为 `student_account_id + job_id + scoring_version`。
2. 同一评分版本内重复重算时更新现有记录。
3. 不符合候选条件的旧推荐设为 `status="stale"` 或 `status="excluded"`。
4. 当前主列表只返回 `status="active"` 且未被忽略的推荐。

### `JobFeedback`

保留现有事件表模式。

状态推导：

1. `saved`: 最近一次 `SAVED` / `UNSAVED` 决定。
2. `ignored`: 是否存在最新有效 `IGNORED`。
3. `applied`: 是否存在最新有效 `APPLIED_MARKED`。

首期不新增反馈状态表，避免 schema 膨胀。

## 6. 后端模块设计

## 6.1 新增学生模块

新增目录：

```text
backend/app/students/
```

文件：

1. `router.py`
2. `preferences.py`
3. `profiles.py`
4. `resumes.py`
5. `schemas.py`
6. `__init__.py`

### `preferences.py`

职责：

1. `get_student_preference(session, student_account_id)`
2. `upsert_student_preference(session, student_account_id, payload)`
3. `build_preference_tags(preference)`
4. `get_preference_completion(preference)`

错误：

1. `student_account_not_found`
2. `invalid_preference_payload`

### `resumes.py`

职责：

1. `create_text_resume_submission(session, student_account_id, raw_text)`
2. `parse_resume_text(raw_text)`
3. `get_latest_resume_submission(session, student_account_id)`
4. `confirm_resume_submission(session, submission_id, confirmed_payload)`

解析规则首版：

1. 技能词典匹配：`Python`、`SQL`、`Excel`、`Tableau`、`React`、`Java`、`产品经理`、`用户研究` 等。
2. 教育字段基于关键词和行模式提取。
3. 经历/项目用标题关键词分段。
4. 无法确定的字段进入 `low_confidence_fields`。

### `profiles.py`

职责：

1. `get_student_profile(session, student_account_id)`
2. `upsert_student_profile_from_confirmed_resume(...)`
3. `calculate_profile_completion(profile, preference)`
4. `build_profile_impact_summary(profile, preference)`

画像完成度规则：

1. 基础信息 20
2. 技能 25
3. 经历/项目 25
4. 偏好方向 20
5. 可用时间/约束 10

## 6.2 推荐模块扩展

现有目录：

```text
backend/app/recommendations/
```

保留或改造现有文件。若文件已经存在，不新建平行实现；只在原模块内做 vendor 适配和项目胶水：

1. `scoring.py`：`[VENDOR-SPEC]` 评分规则 Python port。
2. `explanations.py`：`[PROJECT-GLUE]` vendor scoring 输出到产品解释字段的映射。
3. `service.py`：`[PROJECT-GLUE]` 加载数据、调用评分、upsert 推荐、写日志。
4. `feedback.py`：`[PROJECT-GLUE]` 反馈事件写入和状态聚合。
5. `schemas.py`：`[PROJECT-GLUE]` 前后端 DTO。
6. `router.py`：`[PROJECT-GLUE]` HTTP API 边界。

### `candidates.py`

保留现有 `evaluate_candidate_job()`，扩展：

1. 支持 `job_category` 与 `profile.target_directions` 匹配。
2. 支持 `accept_remote=True` 时城市弱匹配放宽远程职位。
3. 输出更多 `reasons`，供解释和排查使用。

### `scoring.py`

职责：承载 `vendor/career-ops/_mine/05-rule-based-scoring-spec.md` 的 Python 迁移实现，并复用 `vendor/career-ops/role-matcher.mjs` 的标题 token/fuzzy match 逻辑。当前项目中已有的轻量加权公式必须被替换为 vendor 规则，不保留第二套评分算法。

核心类型按 vendor 输出命名或一一映射：

```text
RuleBasedScoreResult
- dimensionScores
- weightedPositiveScore
- penalties
- finalNormalizedScore
- finalDisplayScore
- recommendation
- hardReject
- matchedSkills
- missingMustHaveSkills
- strengths
- risks
```

核心函数：

1. `score_candidate(profile, preference, job, now)`：`[PROJECT-GLUE]` 将 ORM 模型映射到 vendor scoring input 后调用规则评分。
2. `calculate_rule_based_score(candidate, job)`：`[VENDOR-SPEC]` 对应 vendor `RuleBasedScoreService.score()`。
3. `level_for_score(result)`：`[PROJECT-GLUE]` 将 vendor recommendation 映射到 `RecommendationLevel`。
4. `role_tokens(role)` / `role_fuzzy_match(a, b)`：`[VENDOR-CODE]` 从 `role-matcher.mjs` 等价移植。

输入归一化：

1. `profile.skills`、`projects`、`internships` 映射到 `CandidateForScoring.skills` 和 `proofPoints`。
2. `preference.constraints.target_directions`、`StudentProfile.target_directions` 映射到 `targetRoles`。
3. `job.title`、`job.description`、`job.skills`、`job.requirements` 映射到 `JobForScoring`。
4. 城市、远程、薪资、工作类型等字段使用 vendor penalty/fit 规则，不单独创建项目自定义扣分。

禁止事项：

1. 不再维护 `skill_score * 0.35 + direction_score * 0.25 ...` 这类项目自定义公式。
2. 不用 LLM 生成分数。
3. 不让前端参与评分计算。

### `explanations.py`

职责：只把 `RuleBasedScoreResult` 转换为 `Recommendation` 表需要的字段，不重新推导解释。

核心函数：

1. `build_recommendation_explanation(profile, preference, job, breakdown, candidate_decision, now)`

输出：

1. `match_reasons`
2. `missing_requirements`
3. `risk_warnings`
4. `suggested_action`
5. `explanation_version="rules-vendor-v1"`

要求：

1. `match_reasons` 只能来自 vendor `strengths`、`matchedSkills`、高分维度和 proof point。
2. `missing_requirements` 只能来自 vendor `missingMustHaveSkills`。
3. `risk_warnings` 只能来自 vendor `risks`、`penalties`、`hardReject`。
4. 不生成长段自然语言。
5. 前端直接按数组渲染。

### `service.py`

核心函数：

1. `recalculate_recommendations_for_student(session, student_account_id, now, limit=None)`
2. `list_recommendations_for_student(session, query)`
3. `get_recommendation_detail(session, student_account_id, recommendation_id)`
4. `mark_recommendations_stale_for_student(session, student_account_id, reason)`

重算流程：

```text
load student_account
load preference
load confirmed profile
load student-visible jobs
filter candidates
score candidates
build explanations
upsert Recommendation
mark excluded old recommendations
write RecommendationRunLog
return summary
```

失败处理：

1. 缺少偏好：`preference_required`
2. 缺少画像：不失败，按偏好-only 模式保守评分，并在解释中写入风险提示。
3. 无可推荐职位：返回成功 summary，`recommended_count=0`
4. 单个职位评分失败：记录 item error，继续处理其他职位

幂等性：

1. 同一 `scoring_version="rules-vendor-v1"` 下按唯一键 upsert。
2. 重算不会创建重复 active 推荐。
3. 新版本重算成功后，将同一学生同一职位旧 `rules-v1` active 推荐标记为 `stale`。

### `feedback.py`

核心函数：

1. `record_recommendation_feedback(session, student_account_id, recommendation_id, action)`
2. `summarize_feedback_state(session, student_account_id, recommendation_ids)`

反馈动作映射：

1. `save` -> `FeedbackAction.SAVED`
2. `unsave` -> `FeedbackAction.UNSAVED`
3. `ignore` -> `FeedbackAction.IGNORED`
4. `mark_applied` -> `FeedbackAction.APPLIED_MARKED`

首期不实现“取消忽略”；如果需要，可后续新增 `UNIGNORED` 枚举或用 metadata 约定。

## 7. API 设计

API 路由当前保留 `/student/...` 作为学生域资源命名；正式前端消费方是 `frontend/app/match/*`。实施计划不得新增旧 `/student` 前端页面作为主流程，除非显式作为兼容层或临时调试入口。

## 7.1 Router 注册

修改 `backend/app/main.py`：

```python
from app.students.router import router as student_router
from app.recommendations.router import router as recommendations_router

app.include_router(student_router)
app.include_router(recommendations_router)
```

## 7.2 学生偏好 API

### `GET /student/preferences`

Query：

```text
student_account_id: UUID
```

Response：`StudentPreferenceResponse`

字段：

```text
student_account_id
target_cities
target_industries
target_job_types
target_directions
company_preferences
salary_expectation
accept_remote
accept_relocation
accept_small_company
prefer_large_company
constraints
preference_tags
completion
updated_at
```

### `PUT /student/preferences`

Request：`StudentPreferenceUpdateRequest`

保存后：

1. upsert `StudentPreference`。
2. 更新 `preference_tags`。
3. 将当前学生推荐标记为 stale。
4. 可选同步触发推荐重算；首期建议请求参数 `recalculate=false`，前端保存后提示“推荐会重新计算”。

## 7.3 简历和画像 API

### `POST /student/resume-submissions/text`

Request：

```text
student_account_id
raw_text
```

Response：`ResumeSubmissionResponse`

行为：

1. 创建 `ResumeSubmission`。
2. 同步执行规则解析。
3. 成功返回 `parse_status=parsed` 和 `parsed_payload`。
4. 失败返回 `parse_status=failed` 和 `error_message`。

### `GET /student/resume-submissions/latest`

Query：

```text
student_account_id
```

Response：`ResumeSubmissionResponse | null`

### `POST /student/profile/confirm`

Request：

```text
student_account_id
resume_submission_id
confirmed_payload
recalculate: bool = true
```

Response：`StudentProfileResponse`

行为：

1. 更新 `ResumeSubmission.confirmed_payload`。
2. 将 submission 标记为 `confirmed`。
3. upsert `StudentProfile`。
4. 默认同步重算推荐。

### `GET /student/profile`

Query：

```text
student_account_id
```

Response：`StudentProfileResponse`

字段：

```text
student_account_id
school_name
major
grade
graduation_date
availability
internships
projects
skills
certificates
languages
target_directions
confirmed_fields
low_confidence_fields
profile_version
completion
impact_summary
updated_at
```

## 7.4 推荐 API

### `POST /student/recommendations/recalculate`

Request：

```text
student_account_id
limit: int | None
```

Response：`RecommendationRecalculateResponse`

字段：

```text
task_run_id
student_account_id
student_profile_id
candidate_count
recommended_count
high_match_count
scoring_version
explanation_version
errors
```

### `GET /student/recommendations`

Query：

```text
student_account_id
tab: all | high_match | closing_soon | saved | applied
city
job_category
job_type
min_score
include_ignored: bool = false
limit
offset
```

Response：`StudentRecommendationListResponse`

字段：

```text
items
total
limit
offset
has_more
summary
```

Item 字段：

```text
id
job_id
title
company_name
city
job_type
score
level
match_reasons
missing_requirements
risk_warnings
suggested_action
tags
deadline
posted_at
saved
ignored
applied
```

### `GET /student/recommendations/{recommendation_id}`

Query：

```text
student_account_id
```

Response：`StudentRecommendationDetailResponse`

包含：

1. 推荐信息。
2. `JobDetail` 必要字段。
3. `CompanySummary`。
4. 反馈状态。
5. 推荐解释分项。

### `POST /student/recommendations/{recommendation_id}/feedback`

Request：

```text
student_account_id
action: save | unsave | ignore | mark_applied
metadata: dict = {}
```

Response：

```text
recommendation_id
saved
ignored
applied
```

## 8. 前端设计

## 8.1 新增前端 API 边界

正式前端主路由为 `frontend/app/match/*`。本 issue 的前端接入只面向 `/match`，不再以 `frontend/app/student/*` 作为主实施目标。

新增或改造：

```text
frontend/app/match/api.ts
frontend/app/match/actions.ts
```

`api.ts`：

1. `getStudentAccountId()`
2. `fetchStudentPreference()`
3. `saveStudentPreference()`
4. `fetchStudentProfile()`
5. `submitResumeText()`
6. `fetchLatestResumeSubmission()`
7. `confirmStudentProfile()`
8. `fetchStudentRecommendations()`
9. `fetchStudentRecommendationDetail()`
10. `sendRecommendationFeedback()`

`actions.ts`：

1. `savePreferenceAction`
2. `submitResumeTextAction`
3. `confirmProfileAction`
4. `recalculateRecommendationsAction`
5. `recommendationFeedbackAction`

## 8.2 页面接入顺序

### `/match/profile/input`

变更：

1. 从 API 读取初始偏好。
2. 表单提交 `savePreferenceAction`。
3. 保存后 `revalidatePath("/match/profile/input")` 和 `revalidatePath("/match/recommendations")`。
4. 若缺少 `NEXT_PUBLIC_STUDENT_ACCOUNT_ID`，显示配置提示。

首期可保持部分按钮式 UI，但需要可提交真实字段。

### `/match/profile/resume`

变更：

1. 支持粘贴文本提交。
2. 展示最近一次 `ResumeSubmission` 状态。
3. 文件上传区域保留，但提示“首期建议粘贴文本解析”。
4. 解析成功后在 `/match/profile/resume` 或 `/match/profile/input` 内展示确认区；不新增 `/student/profile/confirm` 页面作为主流程。

### `/match/profile/input` 画像确认区

变更：

1. 读取最新 `ResumeSubmission.parsed_payload`。
2. 允许用户确认或编辑主要字段。
3. 提交 `confirmProfileAction`。
4. 成功后跳转或提示查看推荐。

### `/match` 首页或画像摘要区

变更：

1. 读取 `StudentProfileResponse`。
2. 展示真实完成度、技能、经历、低置信字段、影响摘要。
3. 无画像时显示“上传简历 / 粘贴简历”空态。

### `/match/recommendations`

变更：

1. 读取真实推荐列表。
2. tab 和筛选映射到 API query。
3. 收藏/忽略/已投递按钮调用 feedback action。
4. 无推荐时提供“重算推荐”按钮。

### `/match/recommendations/[recommendationId]`

变更：

1. 读取真实推荐详情。
2. 展示职位详情、推荐解释、满足项、欠缺项、风险提示、投递入口。
3. feedback action 与列表保持一致。

## 9. 异步任务与失败处理

## 9.1 Task trigger

首期触发点：

1. 偏好保存：标记 stale，可选同步重算。
2. 画像确认：默认同步重算。
3. 手动按钮：同步重算。

## 9.2 Input / Output 记录

`TaskRun.input_summary`：

```text
student_account_id
student_profile_id
scoring_version
trigger
```

`TaskRun.output_summary`：

```text
candidate_count
recommended_count
high_match_count
stale_count
errors
```

`RecommendationRunLog`：

1. `candidate_count`
2. `recommended_count`
3. `high_match_count`
4. `scoring_version`
5. `explanation_version`
6. `input_summary`
7. `output_summary`
8. `error_reason`

## 9.3 Retry / 幂等

同步首期不设计自动 retry。

幂等保障：

1. 每次重算 upsert 同一 `student_account_id + job_id + scoring_version`。
2. 已不符合候选的旧推荐状态变为 `stale`。
3. 重复执行不会产生重复 active 推荐。

## 9.4 Manual recovery

1. `POST /student/recommendations/recalculate` 可人工重跑。
2. `GET /student/profile` 可检查画像是否存在。
3. `GET /student/preferences` 可检查偏好是否存在。
4. `RecommendationRunLog` 可查重算结果。

## 10. 权限与状态流转

## 10.1 权限边界

首期 dev 模式：

1. 所有学生 API 都要求传 `student_account_id`。
2. service 层验证该 `StudentAccount` 存在。
3. 不允许跨学生读取推荐详情；`recommendation.student_account_id` 必须匹配。

## 10.2 状态流转

### ResumeSubmission

```text
pending -> parsed -> confirmed
pending -> failed
parsed -> failed
```

### StudentProfile

```text
not_created -> created
created -> updated(profile_version + 1)
```

### Recommendation

```text
active -> stale
active -> excluded
stale -> active
```

主列表只展示：

1. `status="active"`
2. 默认排除 ignored
3. 关联 `Job` 仍是学生可见状态

### Feedback

事件追加，不原地覆盖。

列表状态按最新事件或事件存在性推导。

## 11. 错误处理

API 错误码建议：

1. `student_account_not_found` -> 404
2. `preference_required` -> 409
3. `profile_required` -> 409，仅用于必须读取已确认画像的画像编辑/确认接口；推荐重算不使用该错误。
4. `resume_submission_not_found` -> 404
5. `resume_text_required` -> 400
6. `resume_parse_failed` -> 400 或返回 failed 状态
7. `recommendation_not_found` -> 404
8. `recommendation_student_mismatch` -> 403
9. `invalid_feedback_action` -> 400

前端降级：

1. 缺少学生账号配置：显示配置提示。
2. API 失败：显示错误卡片，不崩溃。
3. 无偏好：引导填写偏好。
4. 无画像：引导粘贴简历或确认画像。
5. 无推荐：提供重算按钮和原因说明。

## 12. 可观测性与审计

复用现有：

1. `ApiRequestLog`
2. `TaskRun`
3. `TaskEvent`
4. `RecommendationRunLog`
5. `AiCallLog`，仅未来 AI 分支使用

新增最小事件：

1. 推荐重算开始。
2. 候选筛选完成。
3. 评分解释完成。
4. 推荐 upsert 完成。
5. 推荐重算失败。

反馈事件本身由 `JobFeedback` 记录。

## 13. 测试计划

## 13.1 后端单元测试

新增或扩展：

1. `backend/tests/test_student_preferences_api.py`
   - 创建/更新偏好。
   - preference tags 生成。
   - 缺少学生返回 404。
2. `backend/tests/test_resume_profile_service.py`
   - 粘贴文本解析。
   - 解析失败状态。
   - 确认后生成 `StudentProfile`。
   - 完成度计算。
3. `backend/tests/test_recommendation_scoring.py`
   - `[VENDOR-SPEC]` 使用 `05-rule-based-scoring-spec.md` 中的 Worked Example A/B 做 parity fixture。
   - 覆盖 vendor spec 的 Minimum required tests 1-12。
   - `[VENDOR-CODE]` 验证 `roleTokens()`、`roleFuzzyMatch()` 的 Python 移植与 `role-matcher.mjs` 语义一致。
   - `finalNormalizedScore` 到 `Recommendation.score` 的 0-100 映射稳定。
   - vendor `recommendation` 到本项目 `RecommendationLevel` 的阈值稳定。
   - `missingMustHaveSkills`、`strengths`、`risks`、`penalties` 映射到解释字段。
4. `backend/tests/test_recommendation_service.py`
   - 重算 upsert。
   - stale 旧推荐。
   - 缺少偏好返回错误；缺少画像进入偏好-only 保守推荐。
   - 仅中国地点 ATS 岗位进入首期推荐集合。
   - 写入 `RecommendationRunLog`。
5. `backend/tests/test_student_recommendation_api.py`
   - 推荐列表。
   - 推荐详情。
   - 反馈保存/取消收藏/忽略/已投递。
   - ignored 默认不展示。

保留并扩展：

1. `backend/tests/test_recommendation_candidate_filter.py`
   - 增加方向匹配、远程放宽场景。

## 13.2 前端测试

更新：

1. `frontend/tests/match-pages.test.mjs`
   - 断言 `/match` 页面不再只依赖 `recommendationJobs` 静态数据。
   - 断言存在 match API/action 调用。
   - 断言偏好保存、简历文本提交、推荐反馈 action 文案或函数。

如后续引入页面渲染测试，可增加：

1. 缺少学生账号配置空态。
2. 推荐列表空态。
3. 推荐详情解释区。

## 13.3 手工验证路径

1. 创建或确认一个 dev student account。
2. 设置 `NEXT_PUBLIC_STUDENT_ACCOUNT_ID`。
3. 打开 `/match/profile/input`，保存城市、方向、工作类型。
4. 打开 `/match/profile/resume`，粘贴简历文本并解析。
5. 在 `/match/profile/resume` 或 `/match/profile/input` 确认画像。
6. 打开 `/match` 或画像摘要区，确认画像真实展示。
7. 调用或点击重算推荐。
8. 打开 `/match/recommendations`，确认首期推荐列表优先来自工作地点在中国的 ATS 岗位。
9. 打开推荐详情，确认解释结构。
10. 收藏、忽略、标记已投递，刷新后确认状态保留。

## 14. 实现清单

后端：

1. 核对 `ResumeSubmissionSourceType`、`ResumeParseStatus`、`ResumeSubmission` 现有模型和 migration；缺口只补齐，不重复新增。
2. 在根目录 `backend/app/students/*` 中实现学生域 router/service/schema；按 `/match` 前端需要补齐响应字段。
3. 在根目录 `backend/app/recommendations/scoring.py` 中迁移 `[VENDOR-SPEC]` `05-rule-based-scoring-spec.md`，版本号使用 `rules-vendor-v1`。
4. 移植 `[VENDOR-CODE]` `vendor/career-ops/role-matcher.mjs` 的 token/fuzzy match 逻辑。
5. 在根目录 `backend/app/recommendations/explanations.py` 中实现 vendor scoring 输出映射。
6. 在根目录 `backend/app/recommendations/service.py` 中实现加载数据、调用 vendor-derived scoring、upsert、stale 旧版本、写日志。
7. 在根目录 `backend/app/recommendations/feedback.py` 中实现反馈闭环。
8. 在根目录 `backend/app/recommendations/router.py` 中实现推荐 API。
9. 在职位筛选链路中补“中国地点 ATS 岗位优先”的过滤规则或查询约束。
10. 核对 `backend/app/main.py` router 注册状态。
11. 为 vendor scoring 和 role matcher 增加 parity 测试。
12. 补齐后端 API/service 测试。

前端：

1. 新增或改造 `frontend/app/match/api.ts`。
2. 新增或改造 `frontend/app/match/actions.ts`。
3. 改造 `/match/profile/input`。
4. 改造 `/match/profile/resume`。
5. 改造 `/match` 首页或画像摘要区。
6. 改造 `/match/recommendations`。
7. 改造 `/match/recommendations/[recommendationId]`。
8. 更新 `frontend/tests/match-pages.test.mjs`。

## 15. 剩余风险

1. 首期 `student_account_id` 环境变量是过渡方案，正式登录后需要由 `/match` session/account boundary 替换。
2. 文件上传解析未完整实现，只支持粘贴文本闭环；UI 文案必须讲清楚，避免误导。
3. 规则解析简历会有误差，低置信字段必须暴露给用户确认。
4. 推荐评分是 vendor 规则迁移首版，主要风险在字段映射和 parity，不在重新设计算法。
5. 中国地点识别首期依赖规则匹配，英文/中文混写或模糊地点名可能漏判。
6. `JobFeedback` 事件推导状态在数据量大后可能需要状态快照表；首期先不加。
7. 同步重算在职位量变大后会变慢，后续需要迁移到专用 RQ 队列。

## 16. 下一步

进入 Step 3 Implementation Plan，按以下阶段拆编码任务：

1. 根目录 `backend/` 新后端骨架、模型/API 边界与 vendor 复用清单建立。
2. 偏好 API 与 `/match/profile/input` 接入。
3. 简历文本解析与画像确认。
4. 推荐评分/解释/重算。
5. 中国地点 ATS 岗位过滤与可见职位查询收敛。
6. `/match/recommendations` 列表/详情真实 API 和页面接入。
7. 反馈 API 和页面状态闭环。
8. 测试与手工验证。
