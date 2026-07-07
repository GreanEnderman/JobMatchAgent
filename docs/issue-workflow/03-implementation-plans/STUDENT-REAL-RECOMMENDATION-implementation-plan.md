# STUDENT-REAL-RECOMMENDATION Implementation Plan：基于 career-ops 在根目录 backend 重建正式后端

## 1. Issue 信息

- Issue ID: `STUDENT-REAL-RECOMMENDATION`
- 标题：实现学生画像、求职偏好和职位推荐真实功能
- 设计输入：
  - `docs/issue-workflow/01-issue-briefs/STUDENT-REAL-RECOMMENDATION-brief.md`
  - `docs/issue-workflow/02-technical-designs/STUDENT-REAL-RECOMMENDATION-technical-design.md`
  - `docs/issue-workflow/02-technical-designs/MATCH-FRONTEND-BACKEND-CONTRACT.md`

## 2. 实施目标

前置约束：

1. `frontend/app/match/*` 视为产品基线，不因后端接入而修改页面语义。
2. 后端必须按 `MATCH-FRONTEND-BACKEND-CONTRACT.md` 反向适配 `/match` 前端流程。
3. 如后续需要真实接线，只允许增加极薄连接层，不允许再重写 `/match` 页面来迎合后端。

在不新增依赖、不接入正式认证、不扩展中国本土招聘平台的前提下，基于 `vendor/career-ops` 在根目录 `backend/` 重建正式后端，并交付一条围绕 `/match` 正式前端的真实闭环：

1. `/match/profile/input` 可以保存求职偏好。
2. `/match/profile/resume` 可以粘贴简历文本并生成解析草稿。
3. 用户可以确认画像并生成 `StudentProfile`。
4. 系统基于 `rules-vendor-v1` 评分规则生成真实 `Recommendation`。
5. `/match/recommendations` 和 `/match/recommendations/[recommendationId]` 读取真实推荐结果。
6. 首期推荐结果优先来自现有 ATS 来源中工作地点在中国的岗位。
7. 收藏、忽略、标记已投递会写入 `JobFeedback` 并影响推荐列表状态。

## 3. 架构落点

本计划的正式实施落点是根目录 `backend/`，不是 `v1.0/backend`。

约束如下：

1. `backend/` 作为正式后端代码、测试、迁移、启动与部署目录。
2. `v1.0/backend` 仅作为旧实现参考，不再作为本 issue 的继续改造目标。
3. 关键推荐实现必须复用 `vendor/career-ops`：
   - `[VENDOR-SPEC]` `vendor/career-ops/_mine/05-rule-based-scoring-spec.md`
   - `[VENDOR-CODE]` `vendor/career-ops/role-matcher.mjs`
4. `providers/*.mjs`、`scan.mjs` 不进入本期运行时迁移范围。

## 4. 总体实施顺序

按下面 8 个阶段推进，前一阶段验证通过后再进入下一阶段：

1. `backend/` 新后端骨架与复用边界建立
2. 数据模型与 migration 建立
3. 偏好 API 与 `/match/profile/input` 接入
4. 简历文本解析与画像确认
5. vendor 评分迁移与推荐重算
6. 中国地点 ATS 岗位过滤与可见职位查询收敛
7. `/match/recommendations` 列表/详情与反馈闭环
8. 回归测试与手工验证

排序原因：

1. 当前目标是重建正式后端，第一步必须先稳定 `backend/` 骨架和模块边界。
2. 偏好和画像是推荐输入，必须先于推荐链路稳定。
3. vendor scoring 和中国岗位过滤决定推荐数据面，必须先于推荐页接入。
4. 反馈状态依赖推荐列表和详情存在，放在推荐页之后更稳。

## 5. 可能变更的文件与模块

### 5.1 后端骨架与基础设施

1. `backend/app/main.py`
2. `backend/app/core/*`
3. `backend/app/db/*`
4. `backend/app/models/enums.py`
5. `backend/app/models/students.py`
6. `backend/app/models/recommendations.py`
7. `backend/app/models/jobs.py`
8. `backend/alembic/versions/*`
9. `backend/tests/test_models_metadata.py`
10. `backend/tests/test_migrations.py`

### 5.2 学生域

1. `backend/app/students/preferences.py`
2. `backend/app/students/resumes.py`
3. `backend/app/students/profiles.py`
4. `backend/app/students/router.py`
5. `backend/app/students/schemas.py`

### 5.3 推荐域

1. `backend/app/recommendations/scoring.py`
2. `backend/app/recommendations/service.py`
3. `backend/app/recommendations/feedback.py`
4. `backend/app/recommendations/router.py`
5. `backend/app/recommendations/schemas.py`
6. `backend/app/recommendations/candidates.py`
7. `backend/app/recommendations/explanations.py`

### 5.4 职位域

1. `backend/app/jobs/job_queries.py`
2. `backend/app/jobs/standardization.py`
3. `backend/app/jobs/cleaning.py`
4. 如有需要，新增 `backend/app/jobs/location_filters.py`
5. 如有需要，新增 `backend/app/jobs/role_matching.py`

### 5.5 前端 `/match`

1. `frontend/app/match/api.ts`
2. `frontend/app/match/actions.ts`
3. `frontend/app/match/page.tsx`
4. `frontend/app/match/profile/input/page.tsx`
5. `frontend/app/match/profile/resume/page.tsx`
6. `frontend/app/match/recommendations/page.tsx`
7. `frontend/app/match/recommendations/[recommendationId]/page.tsx`
8. `frontend/tests/match-pages.test.mjs`

### 5.6 后端测试

1. `backend/tests/test_student_preferences_api.py`
2. `backend/tests/test_resume_profile_service.py`
3. `backend/tests/test_recommendation_scoring.py`
4. `backend/tests/test_recommendation_service.py`
5. `backend/tests/test_student_recommendation_api.py`
6. `backend/tests/test_recommendation_candidate_filter.py`
7. `backend/tests/fixtures/datasets/students.json`
8. `backend/tests/fixtures/datasets/recommendation_cases.json`

## 6. 阶段 1：backend 新后端骨架与复用边界建立

目标：在根目录 `backend/` 建立正式后端骨架，并把 vendor 复用边界写死，避免后续实现重新发明逻辑。

实施任务：

1. 建立 FastAPI 应用入口、配置、数据库会话、Alembic、测试目录。
2. 建立模块边界：`models/`、`students/`、`recommendations/`、`jobs/`、`tasks/`。
3. 明确复用边界：
   - `05-rule-based-scoring-spec.md` 作为评分唯一规则来源
   - `role-matcher.mjs` 作为标题 token/fuzzy match 唯一来源
   - `scan.mjs` 与 `providers/*.mjs` 本期不迁移进运行时
4. 核对 `frontend/app/match/*` 当前字段和状态，确保后端 DTO 形状与正式前端对齐。

完成定义：

1. `backend/` 已可承载后续实现。
2. 文档与目录中都明确正式后端落点是 `backend/`。

## 7. 阶段 2：数据模型与 migration 建立

目标：在 `backend/` 中建立满足设计要求的数据层，而不是复用 `v1.0/backend` 的历史迁移链。

实施任务：

1. 建立 `StudentPreference`、`StudentProfile`、`ResumeSubmission`、`Recommendation`、`JobFeedback`、`RecommendationRunLog` 所需模型。
2. 为 `ResumeSubmissionSourceType`、`ResumeParseStatus` 补齐枚举。
3. 明确 `Recommendation` 至少包含：
   - `score`
   - `level`
   - `match_reasons`
   - `missing_requirements`
   - `risk_warnings`
   - `suggested_action`
   - `scoring_version`
   - `explanation_version`
   - `status`
4. 建立 `student_account_id + job_id + scoring_version` 级别的唯一约束。
5. 建立 `backend/` 自己的 migration 基线。

验证：

1. `backend/tests/test_models_metadata.py`
2. `backend/tests/test_migrations.py`

## 8. 阶段 3：偏好 API 与 /match/profile/input 接入

后端文件：

1. `backend/app/students/preferences.py`
2. `backend/app/students/router.py`
3. `backend/app/students/schemas.py`

前端文件：

1. `frontend/app/match/api.ts`
2. `frontend/app/match/actions.ts`
3. `frontend/app/match/profile/input/page.tsx`

实施任务：

1. 完成 `GET /student/preferences` 与 `PUT /student/preferences`。
2. `target_directions` 仍写入 `constraints["target_directions"]`。
3. 真实生成 `preference_tags` 与 `completion`。
4. 保存偏好后允许标记推荐 `stale`，不要求此阶段完成推荐重算。
5. `/match/profile/input` 改为真实 API 读取和提交。

验证：

1. `backend/tests/test_student_preferences_api.py`
2. `frontend/tests/match-pages.test.mjs`

## 9. 阶段 4：简历文本解析与画像确认

后端文件：

1. `backend/app/students/resumes.py`
2. `backend/app/students/profiles.py`
3. `backend/app/students/router.py`
4. `backend/app/students/schemas.py`

前端文件：

1. `frontend/app/match/api.ts`
2. `frontend/app/match/actions.ts`
3. `frontend/app/match/profile/resume/page.tsx`
4. `frontend/app/match/profile/input/page.tsx`
5. `frontend/app/match/page.tsx`

实施任务：

1. 固定 `RESUME_PARSER_VERSION`。
2. 首期只支持粘贴文本。
3. `POST /student/resume-submissions/text` 创建并解析 `ResumeSubmission`。
4. `GET /student/resume-submissions/latest` 返回最近一次解析草稿。
5. `POST /student/profile/confirm` 使用确认值 upsert `StudentProfile`。
6. `/match/profile/resume` 和 `/match/profile/input` 接上真实画像确认流。

验证：

1. `backend/tests/test_resume_profile_service.py`
2. `frontend/tests/match-pages.test.mjs`

## 10. 阶段 5：vendor 评分迁移与推荐重算

后端文件：

1. `backend/app/recommendations/scoring.py`
2. `backend/app/recommendations/service.py`
3. `backend/app/recommendations/router.py`
4. `backend/app/recommendations/schemas.py`
5. 如需要，`backend/app/jobs/role_matching.py`

实施任务：

1. 用 `vendor/career-ops/_mine/05-rule-based-scoring-spec.md` 替换当前简化评分逻辑。
2. 移植 `vendor/career-ops/role-matcher.mjs` 的 token 与 fuzzy match 规则。
3. 版本号固定为：
   - `SCORING_VERSION = "rules-vendor-v1"`
   - `EXPLANATION_VERSION = "rules-vendor-v1"`
4. 保留 score 映射到 `0..100`。
5. 保留 vendor recommendation 到 `RecommendationLevel` 的映射。
6. 缺少画像时走 preference-only 保守推荐，不抛 `profile_required`。
7. 完成 `POST /student/recommendations/recalculate` 与 service 重算闭环。

验证：

1. `backend/tests/test_recommendation_scoring.py`
2. `backend/tests/test_recommendation_service.py`

必须覆盖：

1. Worked Example A/B
2. vendor Minimum required tests 1-12
3. role matcher Python 移植语义
4. recommendation stale 行为

## 11. 阶段 6：中国地点 ATS 岗位过滤与可见职位查询收敛

后端文件：

1. `backend/app/jobs/job_queries.py`
2. `backend/app/recommendations/candidates.py`
3. 如有需要，`backend/app/jobs/standardization.py`
4. 如有需要，`backend/app/jobs/location_filters.py`

实施任务：

1. 定义中国地点规则：
   - `China`
   - `PRC`
   - `Mainland China`
   - `中国`
   - `Beijing` / `北京`
   - `Shanghai` / `上海`
   - `Shenzhen` / `深圳`
   - `Guangzhou` / `广州`
   - `Hangzhou` / `杭州`
   - `Hong Kong` / `香港`
   - `Remote - China`
   - `China Remote`
   - `中国远程`
2. 在学生可见职位查询或推荐候选筛选链路中加入“中国地点优先”约束。
3. 明确只在 ATS 来源集合内优先消费中国岗位，不扩大到中国本土招聘平台。
4. 如果中国 ATS 岗位不足，优先补地点标准化与可见职位过滤，不在本阶段新增 provider。

验证：

1. `backend/tests/test_recommendation_candidate_filter.py`
2. `backend/tests/test_recommendation_service.py`

## 12. 阶段 7：/match/recommendations 列表、详情与反馈闭环

后端文件：

1. `backend/app/recommendations/router.py`
2. `backend/app/recommendations/schemas.py`
3. `backend/app/recommendations/feedback.py`
4. `backend/app/recommendations/service.py`

前端文件：

1. `frontend/app/match/api.ts`
2. `frontend/app/match/actions.ts`
3. `frontend/app/match/recommendations/page.tsx`
4. `frontend/app/match/recommendations/[recommendationId]/page.tsx`
5. `frontend/app/match/ui.tsx`

实施任务：

1. 完成：
   - `GET /student/recommendations`
   - `GET /student/recommendations/{recommendation_id}`
   - `POST /student/recommendations/{recommendation_id}/feedback`
2. `/match/recommendations` 改为真实 API 渲染。
3. `/match/recommendations/[recommendationId]` 改为真实 API 渲染。
4. `save` / `unsave` / `ignore` / `mark_applied` 映射到 `FeedbackAction`。
5. 默认列表排除 ignored。

验证：

1. `backend/tests/test_student_recommendation_api.py`
2. `frontend/tests/match-pages.test.mjs`

## 13. 阶段 8：回归测试与手工验证

配套运行文档：

1. `docs/issue-workflow/03-implementation-plans/STUDENT-REAL-RECOMMENDATION-runbook.md`

后端验证：

```text
cd backend
python -m pytest tests/test_models_metadata.py tests/test_migrations.py
python -m pytest tests/test_student_preferences_api.py tests/test_resume_profile_service.py
python -m pytest tests/test_recommendation_candidate_filter.py tests/test_recommendation_scoring.py tests/test_recommendation_service.py tests/test_student_recommendation_api.py
python -m ruff check .
python -m mypy app
```

前端验证：

```text
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
```

手工验证路径：

1. 创建或确认一个 dev student account。
2. 设置 `NEXT_PUBLIC_STUDENT_ACCOUNT_ID`。
3. 打开 `/match/profile/input`，保存城市、方向、工作类型。
4. 打开 `/match/profile/resume`，粘贴简历文本并解析。
5. 在 `/match/profile/resume` 或 `/match/profile/input` 确认画像。
6. 打开 `/match`，确认画像真实展示。
7. 触发推荐重算。
8. 打开 `/match/recommendations`，确认首期推荐优先来自工作地点在中国的 ATS 岗位。
9. 打开推荐详情，确认解释结构。
10. 收藏、忽略、标记已投递，刷新后确认状态保留。

当前已完成的发布前核对：

1. `backend/.env.example` 已补齐 root backend 的最小本地配置样例。
2. `frontend/.env.example` 已切换为 `/match` 正式链路所需环境变量。
3. root backend 启动后，`GET /health` 已返回 `{"status":"ok","service":"jobmatch-backend"}`。
4. frontend 启动后，`GET /match` 已可访问。
5. 在未配置 `STUDENT_ACCOUNT_ID` 时，`/match` 会按预期展示“缺少学生账号配置”空态。

说明：

1. 这表示正式前后端启动链路已打通。
2. 完整业务手工闭环仍依赖一个可用的 dev student account 和对应数据。
3. 因此阶段 8 / 阶段 E 当前属于“启动验证完成，业务验收待 dev 账号配置”状态。

## 14. 数据迁移策略

1. 本期以 `backend/` 新后端 schema 为准，不沿用 `v1.0/backend` 的历史迁移链。
2. 不要求回填历史 `ResumeSubmission`。
3. recommendation 版本通过 `scoring_version` 并存与 `stale` 处理。
4. 若后续需要导入旧环境数据，另开迁移 issue，不并入本计划。

## 15. 风险与控制

1. `student_account_id` 仍是环境变量。
   控制方式：所有 `/match` 页面显式展示配置缺失空态。
2. vendor 评分迁移可能与本项目字段映射不完全一致。
   控制方式：Worked Example A/B + Minimum required tests 1-12 做 parity。
3. 中国地点规则首期依赖字符串匹配，可能漏判。
   控制方式：先覆盖国家、核心城市和 `Remote - China` 规则。
4. 当前职位库中中国 ATS 岗位可能不足。
   控制方式：先收敛过滤范围，不在本计划内扩本土平台。
5. 同步重算在职位量变大后可能变慢。
   控制方式：保持 service 边界清晰，后续可挂到 RQ。
6. 新后端与 `v1.0/backend` 并存期间，容易出现路径和环境混用。
   控制方式：本期所有正式实现、测试、迁移、启动命令统一落在根目录 `backend/`。

## 16. 完成定义

满足以下条件视为本实施计划完成：

1. 正式后端实施落点明确为根目录 `backend/`。
2. `/match/profile/input` 可保存真实偏好。
3. `/match/profile/resume` 可粘贴文本并生成解析草稿。
4. 画像确认后可生成 `StudentProfile`。
5. 推荐重算使用 `rules-vendor-v1`。
6. 推荐结果优先来自工作地点在中国的 ATS 岗位。
7. `/match/recommendations` 列表和详情从真实 API 渲染。
8. 收藏、忽略、已投递写入 `JobFeedback` 并影响页面状态。
9. 后端测试、前端测试、lint、typecheck、build 已运行并记录结果。
10. 手工路径能完成“偏好 -> 简历 -> 画像 -> 推荐 -> 反馈”闭环。

## 17. 规划完成后的实施阶段

本计划进入正式实施后，不再按“是否还有方案”推进，而按“是否具备上线所需能力”推进。建议收紧为 5 个实施阶段：

### 阶段 A：后端能力封板

目标：把根目录 `backend/` 里的核心能力补齐到可持续开发状态。

范围：
1. 固化 `backend/` 的应用入口、配置、数据库、模型、router、测试基座。
2. 补齐缺失的 migration 基线与启动说明。
3. 固化 vendor 复用边界，避免后续把 `career-ops` 逻辑再次改写成项目私有算法。

退出条件：
1. `backend/` 可独立启动。
2. 模型、枚举、核心 service、测试目录稳定。
3. 所有后续开发都默认只落在 `backend/`。

### 阶段 B：学生输入闭环

目标：先把 `/match` 前端依赖的输入侧能力做实。

范围：
1. 偏好保存与读取。
2. 简历文本提交与解析草稿生成。
3. 画像确认与 `StudentProfile` 生成。
4. 配置缺失、无偏好、无画像等空态与错误态打通。

退出条件：
1. `/match/profile/input` 可真实保存偏好。
2. `/match/profile/resume` 可提交文本并拿到解析结果。
3. 用户可确认画像并写入正式 profile。

### 阶段 C：推荐主链路

目标：把推荐从“可算”推进到“可被正式前端消费”。

范围：
1. 复用 `vendor/career-ops` 的规则评分与 role matcher。
2. 建立 `rules-vendor-v1` 的重算、upsert、stale、日志闭环。
3. 明确“优先使用 ATS 中工作地点在中国的岗位”过滤规则。

退出条件：
1. `POST /student/recommendations/recalculate` 稳定可用。
2. `/match/recommendations` 能读到真实推荐数据。
3. 推荐结果优先来自中国地点 ATS 岗位。

### 阶段 D：前端接入与状态闭环

目标：让正式前端 `/match` 全面脱离 mock。

范围：
1. `/match` 首页画像摘要接入真实 API。
2. `/match/recommendations` 列表接入真实数据。
3. `/match/recommendations/[recommendationId]` 详情接入真实数据。
4. 收藏、忽略、标记已投递的反馈状态回写并在页面反映。

退出条件：
1. `/match` 主路径不再依赖静态 mock 数据。
2. 列表、详情、反馈动作都走正式 API。
3. 页面刷新后状态可保留。

### 阶段 E：验收与上线准备

目标：把“能开发”收口成“能交付”。

范围：
1. 回归后端测试、前端测试、lint、typecheck、build。
2. 走完手工验收路径。
3. 记录剩余风险、已知限制、下一阶段扩展点。
4. 统一以 `docs/issue-workflow/03-implementation-plans/STUDENT-REAL-RECOMMENDATION-runbook.md` 作为本地启动与验收入口文档。

退出条件：
1. 自动化验证通过并留有记录。
2. 手工路径走通“偏好 -> 简历 -> 画像 -> 推荐 -> 反馈”。
3. 明确首版不上线项：正式认证、中国本土招聘平台 provider、新异步队列。
4. 已确认 `/match` 主路由依赖 root `backend/`，不再混用 `v1.0/backend`。

### 阶段间依赖

1. 阶段 A 完成后，才能继续稳定扩展功能。
2. 阶段 B 完成后，阶段 C 的推荐才有可靠输入。
3. 阶段 C 完成后，阶段 D 的 `/match` 才能真正去 mock。
4. 阶段 D 完成后，阶段 E 才有完整验收意义。

### 实施节奏建议

1. 先以“后端单独可验证”为主线完成 A、B、C。
2. 再集中做 `/match` 前端接入，避免前后端同时大面积漂移。
3. 每个阶段结束都保留一轮最小回归，不把所有验证堆到最后。
