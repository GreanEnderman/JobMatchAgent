# MATCH Frontend-Driven Backend Contract

## 1. 目标

本文件用于锁定一个原则：

1. `frontend/app/match/*` 保持为产品基线，不因后端实现方式改变页面结构、交互路径和状态语义。
2. 后端必须反向适配这套前端流程，而不是要求前端改成“后端当前长什么样就怎么接”。
3. 后续如需接入真实后端，允许增加极薄的连接层，但不允许改动 `/match` 现有页面的用户体验语义。

这份契约是 `STUDENT-REAL-RECOMMENDATION` 后续后端实施的前置约束。

## 2. 前端基线范围

以当前这些页面和状态为准：

1. `/match/profile/input`
2. `/match/profile/resume`
3. `/match/recommendations/loading`
4. `/match/recommendations`
5. `/match/recommendations/[recommendationId]`

对应代码来源：

1. `frontend/app/match/ui.tsx`
2. `frontend/app/match/data.ts`
3. `frontend/app/match/runtime.ts`

## 3. 前端真实语义

### 3.1 `/match/profile/input`

这是“输入背景摘要 + 职位偏好”的统一入口页，不是传统表单页。

页面隐含的业务语义：

1. 用户输入两段自然语言：
   - 我的背景 / 简历摘要
   - 我想找什么工作
2. 页面支持三种模式：
   - `default`
   - `supplement`
   - `reset`
3. 页面支持四种状态：
   - `default`
   - `filled`
   - `invalid`
   - `submitting`
4. 点击主 CTA 后，进入推荐生成流程，而不是留在本页做复杂表单校验。
5. 页面上的“上传简历 / 填写结构化简历”是并行入口，不是另一个产品。

后端必须提供的能力语义：

1. 能接收“背景摘要”文本。
2. 能接收“职位偏好”文本。
3. 能根据当前输入返回是否达到 `filled` / `invalid` / `submitting` 所需阈值。
4. 能启动一次推荐生成任务。
5. 能在 `supplement` / `reset` 模式下复用同一套输入保存逻辑。

### 3.2 `/match/profile/resume`

这是“结构化简历补全页”，不是附件管理页。

页面隐含的业务语义：

1. 页面承载的是学生画像补全，而不是标准招聘简历编辑器。
2. 页面关注的结构是：
   - 基本信息
   - 教育经历
   - 实习 / 工作经历
   - 项目经历
   - 技能与证书
3. 页面状态只有三种：
   - `default`
   - `invalid`
   - `saved`
4. “保存并开始匹配”意味着：
   - 结构化信息已可用于推荐
   - 推荐链路可以被触发

后端必须提供的能力语义：

1. 能保存一份结构化学生画像。
2. 能返回画像完整度。
3. 能告诉前端当前是否需要进入 `invalid` 状态。
4. 能在保存后触发推荐准备或重算。

### 3.3 `/match/recommendations/loading`

这是推荐生成中的过渡态，不是单纯装饰页。

页面隐含的业务语义：

1. 推荐生成是异步感知流程。
2. 前端默认相信“推荐生成需要一个短暂处理中状态”。
3. 页面状态只有：
   - `loading`
   - `error`

后端必须提供的能力语义：

1. 能创建一次推荐生成任务。
2. 能查询任务状态。
3. 能在失败时给出明确错误状态，支持前端进入 `error`。

### 3.4 `/match/recommendations`

这是推荐结果主工作台，不是简单列表页。

页面隐含的业务语义：

1. 页面默认展示一组已经完成排序的岗位推荐。
2. 页面有三种主状态：
   - `default`
   - `empty`
   - `error`
3. 页面支持“调整我的信息”这一回流动作。
4. 页面支持“保存职位”。
5. 页面支持“继续寻找”。
6. 页面允许弹出两类覆盖层：
   - `sheet=adjust-info`
   - `dialog=reset-confirm`

后端必须提供的能力语义：

1. 能返回推荐列表。
2. 能区分“正常有结果 / 无结果 / 系统失败”。
3. 能支持单岗位 saved 状态回写。
4. 能支持基于当前学生画像重新计算推荐。
5. 能支持“补充信息”与“重置信息”两条回流路径。

### 3.5 `/match/recommendations/[recommendationId]`

这是推荐详情和决策页，不是单纯 JD 展示页。

页面隐含的业务语义：

1. 详情页必须能解释“为什么推荐给我”。
2. 详情页必须能展示：
   - 核心要求
   - 工作内容
   - 适合人群
   - 推荐理由
3. 详情页状态有：
   - `default`
   - `saved`
   - `applied`
   - `expired`
4. 详情页动作至少包括：
   - 投递 / 跳转原岗位
   - 保存职位
   - 已投递

后端必须提供的能力语义：

1. 能返回单条推荐详情。
2. 能返回结构化推荐解释。
3. 能返回投递入口。
4. 能回写推荐反馈状态：
   - saved
   - applied
   - ignored / expired 相关显示语义

## 4. 前端驱动的后端领域对象

后端需要围绕前端，而不是围绕当前内部模型命名来组织响应。

建议以后端领域对象适配前端语义：

1. `MatchProfileDraft`
   - 对应输入页两段自然语言内容
2. `MatchStudentProfile`
   - 对应结构化画像页
3. `MatchRecommendationRun`
   - 对应 loading 页任务
4. `MatchRecommendationCard`
   - 对应推荐列表单卡片
5. `MatchRecommendationDetail`
   - 对应详情页完整结构

注意：

1. 内部仍可继续复用 `StudentPreference`、`StudentProfile`、`Recommendation`。
2. 但对 `/match` 前端暴露的 DTO，不应直接泄露内部表结构。

## 5. 后端适配策略

### 5.1 适配原则

1. 后端适配前端状态机。
2. 后端适配前端路由动作。
3. 后端适配前端展示字段。
4. 不要求前端理解后端内部模型拆分。

### 5.2 不允许的做法

1. 因为后端已有 `student/preferences`，就要求前端改成标准表单页。
2. 因为后端已有 `resume_submission`，就要求前端去展示后端内部处理中间态字段。
3. 因为后端推荐结果不够结构化，就删减前端详情页信息块。
4. 因为推荐任务是同步实现，就去掉前端 loading 语义。

## 6. 建议的后端对外契约形状

这里不是要求立即改前端，而是规定后端未来应提供什么能力。

### 6.1 输入页

建议能力：

1. `GET /match/profile-draft`
2. `PUT /match/profile-draft`
3. `POST /match/profile-draft/start-matching`

返回语义至少包含：

1. `mode`
2. `state`
3. `background_text`
4. `preference_text`
5. `validation`
6. `next_recommendation_run_id`

### 6.2 简历页

建议能力：

1. `GET /match/profile-structured`
2. `PUT /match/profile-structured`

返回语义至少包含：

1. `state`
2. `completion_score`
3. `missing_fields`
4. `profile_sections`

### 6.3 推荐任务

建议能力：

1. `POST /match/recommendation-runs`
2. `GET /match/recommendation-runs/{run_id}`

返回语义至少包含：

1. `status`
2. `progress_stage`
3. `next_href`
4. `error_code`

### 6.4 推荐列表

建议能力：

1. `GET /match/recommendations`
2. `POST /match/recommendations/{recommendation_id}/save`
3. `POST /match/recommendations/recalculate`

返回语义至少包含：

1. `state`
2. `overview`
3. `items`
4. `saved_job_id`

### 6.5 推荐详情

建议能力：

1. `GET /match/recommendations/{recommendation_id}`
2. `POST /match/recommendations/{recommendation_id}/save`
3. `POST /match/recommendations/{recommendation_id}/apply`

返回语义至少包含：

1. `state`
2. `header`
3. `insights`
4. `requirements`
5. `work_content`
6. `ideal_profile`
7. `actions`

## 7. 与现有 backend 的关系

当前 `backend/` 已有一套偏内部实现导向的资源：

1. `/student/preferences`
2. `/student/profile`
3. `/student/resume-submissions/*`
4. `/student/recommendations/*`

后续建议：

1. 这些接口继续作为内部学生域 API 保留。
2. 在其之上新增 `/match/*` 适配层。
3. `/match/*` 负责把内部模型映射成前端页面真正需要的状态与字段。

这样做的好处：

1. 前端不需要改产品语义。
2. 后端保留内部模型清晰度。
3. 后续可以并行支持更多前端，而不会继续绑死在 mock 数据结构上。

## 8. 最小连接层原则

即使未来接入真实后端，也应只允许一层很薄的桥接：

1. 读取 `/match/*` 接口
2. 把返回值喂给现有页面组件
3. 把页面动作发回 `/match/*`

这层桥接不应重新发明页面状态，不应替代产品逻辑。

## 9. 后续实施顺序

基于本契约，后端后续应按这个顺序推进：

1. 先在 `backend/` 新增 `/match/*` 适配层设计。
2. 再把现有 `student/*` 能力映射进 `/match/*`。
3. 先完成输入页、结构化简历页、推荐列表页、详情页四块核心返回 DTO。
4. 再补推荐运行态和反馈动作。
5. 最后再做那一层极薄的前端连接。

## 10. 当前结论

结论非常明确：

1. 现有 `/match` 前端本质上是一个完整的产品语义原型。
2. 后端后续必须适配它。
3. 不能再用“为了接后端而重做前端”的方式推进。

