# MATCH Frontend-Backend Integration Gap

## 1. Scope

本文档只回答一个问题：

当前保留不变的 `/match` 前端，在正式接入 root `backend/` 之前，还缺哪些后端契约收口工作。

前提保持不变：

1. 不重做 `/match` 前端页面。
2. 不调整 `/match` 路由语义。
3. 由后端 `/match/*` 适配前端，而不是前端适配 `student/*` 内部模型。

## 2. Current status

当前 root `backend/` 已具备：

1. `/match/profile/input` 读写
2. `/match/profile/resume` 读写
3. `/match/recommendations` 列表读取
4. `/match/recommendations/{recommendation_id}` 详情读取
5. `/match/recommendations/recalculate` 触发重算
6. `/match/recommendation-runs/{task_run_id}` 查询任务状态
7. `/match/recommendations/{recommendation_id}/save|unsave|apply|ignore`

这说明：

1. `/match` 后端适配层已经存在，不需要再走 `student/*` 直连方案。
2. 当前剩余工作主要是契约收紧、字段补齐、联调数据准备，而不是重新设计主流程。

## 3. Page-by-page gap check

### 3.1 `/match/profile/input`

前端显式依赖的语义：

1. `mode`
   - `default | supplement | reset`
2. `state`
   - `default | filled | invalid | submitting`
3. `background_text`
4. `preference_text`
5. 开始匹配动作

当前后端已覆盖：

1. `background_text`
2. `preference_text`
3. `state`
   - 目前只稳定输出 `default | filled`
4. 开始匹配动作
   - `POST /match/profile/input/start-matching`

剩余缺口：

1. `mode` 目前仍是固定 `"default"`，没有真实后端语义支撑 `supplement | reset`
2. `invalid` 与 `submitting` 仍未成为稳定后端状态
3. `preference_text` 解析仍较弱，当前更多是轻量关键词拆分
4. 缺少显式 `validation` 输出，不利于前端稳定映射 helper/banner 状态

接线前必须完成：

1. 固定输入页状态机映射规则
2. 增加 `validation`
   - `is_valid`
   - `blocking_reasons`
   - `suggested_next_state`
3. 明确 `mode` 是否由后端持久化，或继续由前端 query 驱动

### 3.2 `/match/profile/resume`

前端显式依赖的语义：

1. `state`
   - `default | invalid | saved`
2. 结构化基础信息
3. 结构化 sections
4. 保存后可直接进入匹配

当前后端已覆盖：

1. `state`
   - 目前稳定输出 `default | saved`
2. basics
3. internships / projects / skills / certificates / languages / target_directions
4. 保存后触发重算

剩余缺口：

1. `invalid` 状态没有独立稳定规则
2. 当前返回结构偏后端 profile 视角，缺少更明确的 section grouping
3. 缺少前端可直接消费的 `missing_fields` / `validation_messages`

接线前必须完成：

1. 固定 resume 页 `invalid` 判定规则
2. 增加显式 validation 字段
3. 补齐 section 级别缺失提示

### 3.3 `/match/recommendations/loading`

前端显式依赖的语义：

1. `state`
   - `loading | error`
2. `next`
3. error 时可回退

当前后端已覆盖：

1. 推荐任务触发
2. 任务状态查询
3. `next_href`

剩余缺口：

1. `progress_stage` 仍过于粗
2. `error_code` 仍直接暴露底层错误文本风险
3. 缺少稳定的 loading 状态枚举映射表

接线前必须完成：

1. 固定 `progress_stage`
   - `queued`
   - `running`
   - `recommendations_ready`
   - `failed`
2. 固定 `error_code` 集合，避免直接透传内部错误字符串

### 3.4 `/match/recommendations`

前端显式依赖的语义：

1. `state`
   - `default | empty | error`
2. `overview`
3. 可直接渲染的 job cards
4. 保存状态回写

当前后端已覆盖：

1. `state`
   - 目前稳定输出 `default | empty`
2. `overview`
3. recommendation cards
4. save/apply/ignore 动作

剩余缺口：

1. `error` 页面态尚无统一返回契约
2. 当前 card 结构仍偏数据模型，未完全贴近 `frontend/app/match/data.ts` 中的展示形状
3. 缺少稳定的展示辅助字段，例如：
   - `action_label`
   - `score_tone`
   - `reason_tone`
   - `reason_icon`

接线前建议完成：

1. 新增前端友好展示字段，避免前端自行根据 level/score 再拼装一层
2. 明确列表 error 何时由接口返回、何时由页面请求失败触发

### 3.5 `/match/recommendations/[recommendationId]`

前端显式依赖的语义：

1. `state`
   - `default | saved | applied | expired`
2. header 信息
3. recommendation cards
4. requirements cards
5. work content
6. ideal profile
7. recruiter / actions

当前后端已覆盖：

1. `state`
   - 目前稳定输出 `default | saved | applied`
2. title / company / city / salary / score
3. description / requirements / skills / reasons / missing_requirements / risk_warnings
4. source_url

剩余缺口：

1. `expired` 状态尚未映射
2. 当前详情仍偏原始 JD + recommendation 数据，不是前端 detail 页面使用的完整结构
3. 缺少结构化 detail blocks：
   - `header`
   - `insights`
   - `requirements_cards`
   - `work_content`
   - `ideal_profile`
   - `actions`

接线前必须完成：

1. 把 detail DTO 收紧成前端页级语义，而不是 recommendation record 语义
2. 明确 `expired` 判定
   - 可基于 `deadline < now`
   - 或 `job.status == closed`

## 4. Summary of required tasks before wiring

按顺序收紧为 6 项：

1. 固定 `/match/profile/input` 状态机与 validation 契约
2. 固定 `/match/profile/resume` invalid 判定与 validation 契约
3. 固定 `/match/recommendations/loading` 任务状态与 error_code 契约
4. 收紧 `/match/recommendations` 卡片 DTO，使其更贴近现有页面展示结构
5. 收紧 `/match/recommendations/{id}` 详情 DTO，使其成为前端 detail 页专用结构
6. 准备稳定联调数据与 runbook

## 5. Execution recommendation

建议接下来按这个顺序继续：

1. 先补 loading / validation / expired 这些状态类契约
2. 再补列表页和详情页展示型 DTO
3. 然后准备 dev 联调数据
4. 最后才做前端最薄接线

这样做的原因是：

1. 当前最大的风险不在“有没有接口”，而在“接口是否足够稳定”
2. 一旦先接前端，再回头改 DTO，会造成二次联调
3. 先把 `/match/*` 契约收紧，可以让前端接线保持极薄
