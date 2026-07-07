# 智能抓取质量升级实施计划

## 目标

基于 [technical-design.md](./technical-design.md) 落地“质量优先”的抓取链路：基础策略只能产出高置信职位，复杂站点默认使用 `playwright_ai`，低置信或非岗位数据不能进入正式 `jobs`。

## 实施原则

- 先保护数据质量，再提升召回率。
- 先用规则实现质量闸门，再为 AI 判断预留接口。
- 优先复用现有 `raw_jobs`、`TaskRun.output_summary` 和 `raw_payload`，避免第一阶段引入过多表结构迁移。
- 所有新抓取的 raw job 必须带 quality metadata。
- 正式职位转正必须通过质量准入。

## 阶段 1：新增质量评估模块

### 任务

新增 `backend/app/jobs/quality.py`。

实现：

- `JobQualityStatus`
- `RecommendedNextAction`
- `JobQualityResult`
- `evaluate_raw_job_candidate(payload, source_metadata)`

质量评估应覆盖：

- 必需字段检查：`title`、`source_url`、`company`、`location`、`description_or_requirements`。
- 公司继承：允许从 `company_name` 或来源名称继承。
- 地点强校验：`requires_location = true` 时缺失地点阻止转正。
- 非岗位识别：隐私政策、服务条款、用户协议、导航卡片、分类入口。
- 有效详情判断：`description` 或 `requirements` 任意一个满足长度或岗位语义信号即可。
- 状态判定：`valid_candidate`、`needs_ai_crawl`、`low_confidence`、`invalid_non_job`、`parse_failed`。

### 验收

- 单元测试覆盖完整职位、缺地点、继承公司、requirements-only、隐私政策、服务条款、分类入口、过短文本。
- 质量评估结果包含 `status`、`score`、`missing_fields`、`blocking_reasons`、`non_job_signals`、`recommended_next_action`。

## 阶段 2：抓取链路接入质量评估

### 任务

改造 `backend/app/jobs/crawling.py`。

在每个 detail payload upsert 前执行质量评估：

```text
extract detail
  -> evaluate_raw_job_candidate
  -> attach quality to raw_payload
  -> decide whether this candidate counts as usable
  -> upsert raw job when useful for diagnostics or future review
```

输出摘要增加：

- `quality_counts`
- `recommended_next_action`
- `blocking_reasons`
- `valid_candidate_count`
- `blocked_candidate_count`

### 验收

- `valid_candidate` 会保存 raw job 并计入可用候选。
- `low_confidence` 可以保存 raw job，但不计入可用候选。
- `invalid_non_job` 默认保存诊断或跳过持久化，但必须进入任务摘要计数。
- 所有新保存 raw job 的 `raw_payload.quality` 都存在。

## 阶段 3：限制基础策略成功门槛

### 任务

对 `http` 和普通 `playwright` 添加严格成功规则。

规则：

- 只有至少 1 个 `valid_candidate` 时，基础策略任务才能标记为成功。
- 如果所有候选都是 `needs_ai_crawl`，任务错误原因为 `basic_fetch_low_confidence_requires_playwright_ai`。
- 如果所有候选都是 `invalid_non_job`，任务错误原因为 `only_non_job_content_found`。
- 如果所有候选都是 `parse_failed` 或无有效候选，任务错误原因为 `no_valid_job_candidate_found`。
- 基础策略缺少地点、有效详情或公司时，不能让任务表现为“完成可用职位抓取”。

### 验收

- HTTP 抓到完整职位时成功。
- HTTP 抓到隐私政策时失败。
- HTTP 抓到缺地点职位时不能成功。
- 普通 Playwright 抓到导航卡片时不能成功。
- 任务摘要能说明为什么需要 `playwright_ai`。

## 阶段 4：标准化前质量拦截

### 任务

改造 `backend/app/jobs/standardization.py`。

标准化前读取 `raw_payload.quality.status`。

准入规则：

| status | 标准化 |
| --- | --- |
| `valid_candidate` | 允许 |
| `needs_ai_crawl` | 拒绝 |
| `low_confidence` | 拒绝 |
| `invalid_non_job` | 拒绝 |
| `parse_failed` | 拒绝 |
| 缺少 quality | 即时评估；失败则拒绝 |

拒绝原因：

- `raw_job_requires_ai_crawl`
- `raw_job_low_confidence`
- `raw_job_invalid_non_job`
- `raw_job_parse_failed`
- `raw_job_quality_missing`

### 验收

- 低置信 raw job 不能转为正式职位。
- 非岗位 raw job 不能转为正式职位。
- 缺地点 raw job 不能转为正式职位。
- 继承公司且字段完整的 raw job 可以转正。
- requirements-only 但有效的 raw job 可以转正。

## 阶段 5：来源 metadata 默认策略

### 任务

梳理来源创建、候选来源转正、手动编辑来源 metadata 的路径。

复杂站点默认 metadata：

```json
{
  "fetch_mode": "playwright_ai",
  "quality_policy": "strict",
  "allow_company_inheritance": true,
  "requires_location": true
}
```

对高价值复杂站点增加默认规则：

- 华为：`playwright_ai`
- 腾讯：`playwright_ai`
- 阿里：`playwright_ai`

### 验收

- 新增复杂公司招聘来源时默认使用 `playwright_ai`。
- 候选来源转正式来源时保留或生成质量相关 metadata。
- 不再让复杂站点默认从 `http` 开始。

## 阶段 6：API 与前端诊断字段

### 任务

后端接口返回来源最近质量诊断。

建议字段：

- `latest_task_status`
- `latest_task_error`
- `latest_strategy`
- `latest_quality_counts`
- `latest_recommended_next_action`
- `recent_raw_jobs_count`
- `recent_valid_candidates_count`
- `recent_blocked_candidates_count`

前端来源详情页展示：

- 当前策略。
- 最近任务状态。
- 质量计数。
- 推荐下一步动作。
- 缺失字段和阻断原因。
- 访问过的页面和子页面数量。

### 验收

- 低置信基础抓取结果显示“需要智能抓取”，不是“成功完成”。
- 来源详情页能看到 `valid_candidate`、`low_confidence`、`invalid_non_job` 数量。
- 运营人员能从页面判断下一步是“智能重新抓取”“标准化有效候选”还是“人工审核”。

## 阶段 7：回归测试矩阵

### 后端测试

- `tests/test_job_quality.py`
- `tests/test_job_crawling_service.py`
- `tests/test_job_standardization_service.py`
- `tests/test_job_source_api.py`

覆盖场景：

- 完整职位成功。
- 缺地点失败。
- 公司继承成功。
- requirements-only 成功。
- 隐私政策失败。
- 服务条款失败。
- 分类入口不转正。
- 基础策略低置信触发 `needs_ai_crawl`。
- `playwright_ai` 写入 quality counts。
- 标准化拒绝低置信和非岗位 raw job。

### 前端测试

- 来源详情页展示质量摘要。
- 来源详情页展示推荐下一步动作。
- 抓取失败原因显示为可理解文案。
- 手动触发智能抓取入口可见。

## 推荐开发顺序

1. `quality.py` 和单元测试。
2. 抓取链路接入 quality，但先不改变策略成功行为。
3. 开启基础策略严格成功门槛。
4. 标准化前增加 quality gate。
5. 来源 metadata 默认策略。
6. API 和前端诊断展示。
7. 补齐端到端回归测试。

## 风险与回滚

- 如果误拒绝真实职位，可以先调整规则阈值，不需要回滚整体链路。
- 如果历史 raw jobs 缺少 quality 导致转正失败，可以启用即时评估兼容模式。
- 如果 `playwright_ai` 成本过高，可以只对复杂来源和 `needs_ai_crawl` 来源启用。
- 如果前端诊断字段不足，优先扩展 `TaskRun.output_summary`，避免新增表结构。

## 完成定义

- 新抓取 raw jobs 均带 quality metadata。
- `http` / 普通 `playwright` 不能因低质量候选而成功。
- 非岗位页面不能进入正式 `jobs`。
- 缺地点职位不能转正。
- 复杂招聘站默认使用 `playwright_ai`。
- 来源详情页能解释抓取质量和下一步动作。
