# STUDENT-REAL-RECOMMENDATION Brief：实现画像、偏好和职位推荐真实功能

## Issue ID 和标题

- Issue ID: `STUDENT-REAL-RECOMMENDATION`
- 标题: 实现学生画像、求职偏好和职位推荐的真实功能闭环
- Issue 类型: Standard business feature + data pipeline / async task

## 来源参考

1. `docs/base/Issues.md`
   - `ISS-014` 学生求职偏好数据模型与 API
   - `ISS-015` 学生求职偏好填写页面
   - `ISS-016` 简历上传与文件管理
   - `ISS-017` 简历解析能力函数
   - `ISS-018` 简历解析确认与学生画像生成
   - `ISS-020` 推荐候选筛选
   - `ISS-021` 推荐排序规则
   - `ISS-022` 推荐解释生成
   - `ISS-023` 推荐结果存储与推荐重算任务
   - `ISS-024` 学生推荐职位列表与详情页面
   - `ISS-025` 收藏、忽略、已投递反馈
2. `docs/base/Architecture.md`
   - 学生画像链路
   - 推荐链路
   - 反馈链路
3. `docs/base/ModuleRequirements.md`
   - `M02` 学生求职意愿模块
   - `M03` 简历解析与学生画像模块
   - `M10` 推荐候选筛选模块
   - `M11` 推荐排序与解释模块
   - `M12` 学生职位工作台模块
   - `M16` 指标与反馈模块
4. `docs/page-design/student-frontend-design.md`
   - `/student/preferences`
   - `/student/profile`
   - `/student/profile/resume`
   - `/student/profile/confirm`
   - `/student/recommendations`
   - `/student/recommendations/[recommendationId]`
5. 当前代码状态
   - 后端已有 `StudentPreference`、`StudentProfile`、`Recommendation`、`JobFeedback` 模型。
   - 后端已有 `backend/app/recommendations/candidates.py` 候选筛选雏形。
   - 前端已有学生端静态页面与 `frontend/app/student/data.ts` mock 数据。
   - 后端尚缺学生端真实 API、推荐排序/解释/存储服务、推荐重算任务、简历上传解析链路。

## 问题陈述

当前学生端页面已经具备较完整的信息架构和视觉原型，但数据仍主要来自静态 mock，学生填写偏好、上传简历、确认画像、查看推荐、收藏/忽略/标记投递之间没有形成真实数据闭环。

后端虽然已经建立了核心表模型和部分候选筛选规则，但缺少：

1. 学生端 API 边界。
2. 偏好保存后的推荐重算触发。
3. 简历上传、文本提取、解析结果确认和 `StudentProfile` 生成。
4. 候选筛选后的评分、解释和 `Recommendation` 入库。
5. 学生推荐列表、详情、反馈状态的真实查询。
6. 反馈事件对推荐列表状态的影响。

因此本功能的目标不是新增页面原型，而是把现有学生端从“静态演示”推进到“可保存、可计算、可解释、可反馈”的真实 MVP。

## 用户和系统价值

对学生：

1. 保存求职偏好后，系统能真正按城市、方向、工作类型筛掉明显不相关职位。
2. 上传或粘贴简历后，系统能生成可确认的画像，并让推荐理由更具体。
3. 推荐列表能展示真实职位、推荐指数、推荐理由、缺口和风险提示。
4. 收藏、忽略、已投递可以改变列表展示，减少重复处理。

对运营和系统：

1. 推荐只消费标准职位库和已确认画像，保持模块边界清晰。
2. 推荐结果可追溯到 `StudentProfile`、`Job`、评分版本和解释版本。
3. 学生反馈可沉淀为后续推荐优化和指标分析基础。
4. 推荐重算失败可被任务日志排查。

## 范围内

### 1. 求职偏好真实化

1. 提供学生端读取、创建、更新 `StudentPreference` API。
2. 前端 `/student/preferences` 接入真实读取和保存。
3. 偏好保存后更新 `preference_tags`，并触发或标记推荐重算。
4. 支持目标城市、目标行业、目标岗位方向、工作类型、薪资期望、远程/异地/公司偏好、约束备注。

### 2. 简历上传与画像生成 MVP

1. 支持上传文件或粘贴简历文本。
2. 保存简历提交记录或解析快照，至少保留原始文本、文件信息、解析状态、错误信息。
3. 实现首版简历解析能力：优先规则解析 + 可选 AI 能力边界。
4. 生成待确认字段，包括基础信息、教育背景、技能、经历、项目、证书、低置信字段。
5. `/student/profile/confirm` 支持确认或修正解析结果。
6. 确认后生成或更新 `StudentProfile`，并触发或标记推荐重算。

### 3. 推荐计算真实化

1. 复用并扩展 `backend/app/recommendations/candidates.py`，完成候选筛选。
2. 新增推荐评分服务，输出 `score`、`level`、分项得分和评分版本。
3. 新增推荐解释服务，输出 `match_reasons`、`missing_requirements`、`risk_warnings`、`suggested_action`。
4. 新增推荐重算服务或任务，将结果 upsert 到 `Recommendation`。
5. 推荐只读取可推荐的 `Job`，排除关闭、下架、异常、重复、质量不合格和不符合学校定向范围的职位。

### 4. 学生推荐列表与详情接入真实 API

1. 提供推荐列表 API，支持筛选全部、高匹配、快截止、已收藏、已投递、城市、岗位、工作类型、推荐等级。
2. 提供推荐详情 API，返回职位详情、推荐解释、满足项、欠缺项、风险提示和投递入口。
3. 前端 `/student/recommendations` 和 `/student/recommendations/[recommendationId]` 从真实 API 读取。
4. 处理无偏好、无画像、推荐生成中、无推荐、加载失败等状态。

### 5. 反馈闭环

1. 提供收藏、取消收藏、忽略、标记已投递、取消或更新投递状态 API。
2. 写入 `JobFeedback`。
3. 推荐列表基于反馈状态展示 `saved`、`ignored`、`applied`。
4. 已忽略职位默认不再出现在主推荐列表。

## 范围外

1. 不在本期实现完整正式认证体系；可沿用 dev student account 或当前项目已有用户边界。
2. 不在本期强制实现 `pgvector`；`ISS-019` 可作为后续增强，首版以规则评分为主。
3. 不在本期实现复杂机器学习个性化排序。
4. 不在本期实现站内提醒；`ISS-027` 到 `ISS-029` 后续处理。
5. 不在本期实现企业定向推荐扩展；可保留兼容，不作为主路径。
6. 不新增前端状态管理依赖。
7. 不把推荐逻辑写进前端页面。

## 依赖

已具备：

1. `Job`、`JobSource`、`RawJob`、`NormalizedJob` 等职位数据模型。
2. `StudentPreference`、`StudentProfile`、`Recommendation`、`JobFeedback` 基础模型。
3. 标准职位库、职位质量和状态维护能力。
4. 学生端静态页面和设计文档。
5. 候选筛选单元测试基础。

仍需补齐：

1. 学生端后端 router 和 service 边界。
2. 推荐服务层和推荐重算任务。
3. 简历解析数据承载模型或 JSON 快照策略。
4. API response schema。
5. 前端 API 调用层和 server action。
6. 回归测试数据覆盖画像、偏好、推荐、反馈。

## 验收标准

### 偏好

1. 学生可以打开 `/student/preferences`，看到已保存偏好。
2. 学生可以保存偏好，刷新后数据仍存在。
3. 保存偏好后，系统记录 `updated_at`，并产生推荐重算标记或任务。
4. 候选筛选能读取保存后的城市、岗位方向和工作类型偏好。

### 画像

1. 学生可以上传简历文件或粘贴简历文本。
2. 解析成功后可以进入 `/student/profile/confirm` 查看待确认字段。
3. 学生确认后生成或更新 `StudentProfile`。
4. `/student/profile` 展示真实画像完成度、技能、经历、低置信字段和推荐影响摘要。
5. 推荐模块只读取确认后的画像字段。

### 推荐

1. 推荐重算后，`Recommendation` 表有对应学生和职位结果。
2. 每条推荐有 0-100 `score`、`level`、`match_reasons`、`missing_requirements`、`risk_warnings`、`suggested_action`。
3. 已关闭、已下架、异常、重复、信息不完整、学校范围不匹配的职位不会进入推荐主列表。
4. `/student/recommendations` 显示真实推荐列表，并支持基本筛选。
5. `/student/recommendations/[recommendationId]` 显示真实详情和解释。

### 反馈

1. 学生可以收藏、取消收藏、忽略、标记已投递。
2. 反馈写入 `JobFeedback`。
3. 已收藏和已投递状态刷新后仍存在。
4. 已忽略职位默认不出现在主推荐列表。

### 验证

1. 后端单元测试覆盖偏好保存、画像确认、候选筛选、评分解释、推荐入库、反馈状态。
2. 前端测试覆盖学生偏好页、画像页、简历页、推荐列表页、推荐详情页的真实数据调用边界或源码断言。
3. 可通过手工路径完成“保存偏好 -> 上传/粘贴简历 -> 确认画像 -> 重算推荐 -> 浏览推荐 -> 收藏/忽略/已投递”闭环。

## 风险和开放问题

1. 当前没有看到正式学生登录态；需要决定首期用 dev student account、URL 参数、环境变量，还是已有用户会话。
2. 简历文件解析会涉及 PDF/DOCX/RTF 文本提取能力；如果不新增依赖，首版可先支持粘贴文本和纯文本路径，文件上传作为存储与状态能力。
3. AI 简历解析和推荐解释可能依赖 `.env` 中的 OpenAI 配置；需要设计无 key 时的规则降级。
4. `StudentPreference.target_job_types` 当前字段名与 `Job.job_type` 语义接近，但页面“岗位方向”更像 `job_category` 或 `target_directions`，技术设计中需要统一字段映射。
5. 推荐重算可能是同步 API、后台 RQ 任务或两者兼容；需要在技术设计阶段明确首期策略。
6. 当前前端学生页是 Server Component 静态读 mock，接入真实写操作时需要选择 server action 还是 client component 局部交互。

## 推荐实施拆分

建议不要一次性混做全部 `ISS-014` 到 `ISS-025`。推荐按可验证闭环拆成 5 个阶段：

1. `Phase 1` 偏好 API + `/student/preferences` 接入真实保存。
2. `Phase 2` 画像数据 API + 粘贴文本解析 MVP + `/student/profile` 和 `/student/profile/confirm` 接入。
3. `Phase 3` 推荐候选筛选 + 规则评分 + 解释生成 + `Recommendation` upsert。
4. `Phase 4` 推荐列表/详情 API + `/student/recommendations` 真实数据接入。
5. `Phase 5` 收藏/忽略/已投递反馈 API + 列表状态闭环。

`Phase 2` 的文件上传和 AI 解析可以先按最小可用能力实现，避免它卡住 `Phase 3` 的推荐闭环。

## 推荐下一步

进入 Step 2 Technical Design，重点解决：

1. 学生端 API 路由和 dev student account 策略。
2. `StudentPreference` 和页面字段映射。
3. 简历提交/解析结果是否新增模型，还是先用 `StudentProfile` JSON 字段承载。
4. 推荐评分公式、解释结构和版本号。
5. 推荐重算任务触发方式和幂等 upsert 策略。
6. 前端从 mock 数据迁移到真实 API 的文件级方案。
