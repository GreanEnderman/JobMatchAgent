# 智能抓取质量升级技术设计

## 背景

当前抓取链路可能会把不完整的页面片段当作成功的原始职位结果。对于动态招聘网站，基础 HTTP 或普通 Playwright 抽取可能抓到隐私政策、服务条款、导航卡片、岗位分类入口按钮，或者不完整的渲染文本，然后错误地把抓取任务标记为已完成。

这会造成不健康的数据：较弱的抓取策略看起来“成功”后，系统可能会跳过更强的智能抓取策略。

本次升级把“职位详情质量”作为抓取成功的首要条件。系统应当宁可少抓干净数据，也不能多抓脏数据。

## 目标

- 抓取职位详情记录，而不是普通网页文本。
- 防止非岗位页面进入正式 `jobs` 表。
- 允许低置信候选保存在 `raw_jobs`，但必须明确标记质量状态。
- 原始职位转为正式职位前必须具备 `location`。
- 当来源可信时，允许从来源 metadata 继承 `company`。
- 当 `description` 或 `requirements` 任意一个有效时，允许转为正式职位。
- 复杂招聘站默认使用智能 Playwright 抽取。
- 抓取诊断信息必须足够清晰，能够解释一个来源为什么成功、失败，或者需要 AI 抓取。

## 非目标

- 本设计不要求实现一个覆盖所有招聘网站的万能爬虫。
- 本设计不要求替换所有来源专用适配器。
- 本设计不要求所有网站都只能使用 AI 抽取。
- 本设计不允许低置信数据转为正式职位。

## 核心决策

`http` 和普通 `playwright` 只作为高置信快速路径。它们只有在产出完整职位详情数据时才能成功。如果它们产出的是不完整、模糊或非岗位数据，结果必须被标记为低置信或 `needs_ai_crawl`，不能被视为成功。

华为、腾讯、阿里等复杂网站应默认使用 `playwright_ai`，或者使用基于 Playwright 自动化的站点适配器。

## 正式职位必需字段

原始职位只有满足所有必需条件后，才能转为正式职位：

- `title` 存在，并且看起来像岗位标题。
- `source_url` 存在，并且可以追溯到原始来源。
- `company` 存在。允许从来源 metadata 继承。
- `location` 存在。转正前必须具备地点。
- `description` 或 `requirements` 包含有效的职位详情文本。
- 候选内容没有被识别为非岗位页面。

## 推荐字段

以下字段可以提升后续匹配效果，应在可用时尽量抽取：

- `department`
- `job_type`
- `category`
- `publish_date`
- `apply_url`
- `experience`
- `education`
- `salary`
- `headcount`
- `work_mode`
- `tags`
- `benefits`

## 原始职位质量状态

抓取器应当给每一条持久化的原始职位附加质量 metadata。

```json
{
  "quality": {
    "status": "valid_candidate",
    "score": 0.86,
    "required_fields": {
      "title": true,
      "source_url": true,
      "company": true,
      "location": true,
      "description_or_requirements": true
    },
    "missing_fields": [],
    "non_job_signals": [],
    "recommended_next_action": "standardize"
  }
}
```

### 质量结果字段定义

质量评估结果必须使用稳定结构，避免后续抓取、标准化和前端各自解释字段。

```json
{
  "status": "valid_candidate",
  "score": 0.86,
  "required_fields": {
    "title": true,
    "source_url": true,
    "company": true,
    "location": true,
    "description_or_requirements": true
  },
  "missing_fields": [],
  "blocking_reasons": [],
  "non_job_signals": [],
  "positive_job_signals": ["岗位职责", "任职要求"],
  "inherited_fields": ["company"],
  "recommended_next_action": "standardize"
}
```

字段含义：

- `status`：质量状态，决定后续流程。
- `score`：0 到 1 的置信分，用于排序和诊断，不直接替代硬性准入规则。
- `required_fields`：正式职位必需字段是否满足。
- `missing_fields`：缺失字段，例如 `location`、`description_or_requirements`。
- `blocking_reasons`：阻止进入下一阶段的原因，例如 `missing_location`。
- `non_job_signals`：命中的非岗位信号。
- `positive_job_signals`：命中的岗位正向信号。
- `inherited_fields`：从来源 metadata 继承得到的字段，例如 `company`。
- `recommended_next_action`：建议下一步动作。

支持的状态：

- `valid_candidate`：原始职位看起来是真实岗位，可以进入解析和标准化。
- `needs_ai_crawl`：基础抽取不足，应使用智能 Playwright 重新抓取。
- `low_confidence`：数据可能是岗位，但不完整，不足以转为正式职位。
- `invalid_non_job`：数据明确不是岗位。
- `parse_failed`：页面已抓取，但无法结构化为职位候选。

推荐下一步动作：

- `standardize`：允许进入标准化。
- `retry_with_playwright_ai`：基础策略结果不足，应升级智能抓取。
- `keep_raw_only`：保留原始候选，但不进入标准化。
- `reject`：明确拒绝，不进入后续处理。
- `manual_review`：需要人工判断或补充来源配置。

## 可编码质量规则

### 字段完整性规则

质量评估器应先做硬性字段检查：

- `title`：去除空白后长度至少为 2，不能命中标题黑名单。
- `source_url`：必须存在，并且是可解析 URL 或可追溯的站内定位 URL。
- `company`：优先使用 payload 中的公司；如果缺失且 `allow_company_inheritance = true`，从 `company_name` 或来源名称继承。
- `location`：必须存在；如果 `requires_location = true`，缺失时阻止转正。
- `description_or_requirements`：`description` 或 `requirements` 任意一个有效即可。

### 有效详情文本规则

`description` 或 `requirements` 满足以下条件之一即可视为有效：

- 文本长度大于等于 30 个中文字符或 60 个英文字符。
- 命中至少 1 个职责类正向信号，例如 `岗位职责`、`职位描述`、`工作职责`。
- 命中至少 1 个要求类正向信号，例如 `任职要求`、`资格要求`、`经验`、`本科`。

以下情况视为无效详情文本：

- 只有按钮、导航、面包屑或页脚文本。
- 只有公司介绍，没有岗位职责或任职要求。
- 文本长度过短，且没有任何正向岗位信号。
- 命中明确的非岗位页面信号。

### 标题规则

标题必须像岗位名称。以下标题应判定为非岗位或低置信：

- `隐私政策`
- `服务条款`
- `用户协议`
- `查看岗位`
- `搜索职位`
- `全部职位`
- `工作类别`
- `加入我们`
- `首页`
- `招聘官网`

以下标题通常可作为岗位正向信号：

- 包含 `工程师`、`经理`、`专家`、`顾问`、`实习生`、`运营`、`销售`、`设计师`、`分析师`。
- 包含明确岗位方向，例如 `后端`、`前端`、`算法`、`产品`、`测试`、`安全`、`数据`。

### 状态判定规则

质量状态按以下优先级判定：

1. 命中强非岗位信号时，状态为 `invalid_non_job`。
2. 缺少 `source_url` 或 `title` 时，状态为 `parse_failed`。
3. 基础策略缺少多个必需字段时，状态为 `needs_ai_crawl`。
4. 缺少 `location` 时，状态为 `low_confidence`，并阻止转正。
5. 缺少有效 `description_or_requirements` 时，状态为 `low_confidence`。
6. 必需字段全部满足且没有阻断原因时，状态为 `valid_candidate`。

`http` 和普通 `playwright` 的低质量结果不能把抓取任务标记为成功；`playwright_ai` 抽取到的低质量结果可以保存为 raw 诊断，但也不能进入正式职位。

## 非岗位识别

质量评估器应当在标准化前拒绝明显的非岗位内容。

无效内容示例：

- 隐私政策页面。
- 服务条款页面。
- 用户协议页面。
- 导航卡片。
- 岗位分类入口卡片。
- 搜索框。
- “查看岗位”按钮。
- “全部职位”链接。
- 空详情页。
- 只有通用招聘宣传文案的页面。

初始负向信号：

- `隐私政策`
- `服务条款`
- `用户协议`
- `查看岗位`
- `搜索职位`
- `全部职位`
- `工作类别`
- `加入我们`
- `Privacy Policy`
- `Terms of Service`

初始正向岗位信号：

- `岗位职责`
- `职位描述`
- `工作职责`
- `任职要求`
- `资格要求`
- `工作地点`
- `本科`
- `经验`
- `工程师`
- `产品经理`
- `运营`
- `销售`
- `实习`
- `全职`

## 策略模型

### 策略 1：HTTP 静态抓取

仅用于职位链接和职位详情都直接存在于静态 HTML 中的网站。

成功要求：

- 完整的正式职位必需字段可用。
- 详情文本存在，并且不是页面外壳文本。
- 没有检测到非岗位信号。

失败或升级条件：

- 缺少 `location`。
- 缺少有效的 `description` 和 `requirements`。
- 只抽取到了导航或政策类内容。
- 结果应标记为 `needs_ai_crawl`，或以明确原因失败。

### 策略 2：普通 Playwright

仅用于渲染后的 DOM 已经直接包含完整职位详情的网站。

它不能被当作智能浏览器 Agent 使用。它不应该负责复杂的多步导航、语义点击、深层子页面遍历或详情展开。

成功要求与 HTTP 静态抓取相同。

### 策略 3：Playwright AI

用于动态招聘网站。

职责：

- 打开渲染页面。
- 点击岗位入口按钮。
- 访问子页面。
- 滚动并等待动态内容。
- 识别职位卡片。
- 打开详情页或详情面板。
- 抽取结构化职位字段。
- 附加已访问页面、候选项和被拒绝项的诊断信息。

### 策略 4：站点适配器

用于行为稳定但需要定制逻辑的高价值网站。

示例：

- 华为招聘站。
- 腾讯招聘站。
- 阿里招聘站。

适配器可以提供导航提示、已知子页面 URL、选择器或站点专用 API 规则，但仍然必须使用同一套质量评估器。

### 策略 5：人工审核

当自动化无法可靠分类或抽取某个来源时使用。

人工审核可以更新来源 metadata、补充导航提示、批准候选，或拒绝低置信来源。

## 策略编排

推荐流程：

```text
job source metadata
  -> strategy selector
  -> selected fetch/extraction strategy
  -> raw candidate extraction
  -> quality evaluator
  -> raw_jobs persistence with quality metadata
  -> parsing/standardization only for valid_candidate
  -> official jobs only after strict validation
```

如果所有抽取候选都是低置信、无效或缺少必需字段，基础策略不能返回最终成功。

### 状态流转表

| 质量状态 | raw_jobs 是否保存 | 是否进入标准化 | 任务结果 | 推荐动作 |
| --- | --- | --- | --- | --- |
| `valid_candidate` | 是 | 是 | 可成功 | `standardize` |
| `needs_ai_crawl` | 是 | 否 | 基础策略不能成功 | `retry_with_playwright_ai` |
| `low_confidence` | 是 | 否 | 不算完整成功 | `keep_raw_only` 或 `manual_review` |
| `invalid_non_job` | 可选，默认保存诊断 | 否 | 失败或部分失败 | `reject` |
| `parse_failed` | 可选，默认保存诊断 | 否 | 失败或部分失败 | `manual_review` |

### 策略升级规则

策略升级必须明确，避免基础策略“半成功”后阻断更强策略。

- 当 `fetch_mode` 是 `http` 或普通 `playwright`，且所有候选均不是 `valid_candidate` 时，任务不得标记为 `SUCCEEDED`。
- 如果任意候选状态为 `needs_ai_crawl`，任务输出摘要中必须包含 `recommended_next_action = retry_with_playwright_ai`。
- 第一阶段不要求自动 enqueue 新的 `playwright_ai` 任务；可以先标记并在前端提供“智能重新抓取”按钮。
- 第二阶段可以增加自动升级：基础策略低置信时自动创建同来源的 `playwright_ai` crawl task。
- 对于 `site_complexity = dynamic_spa` 或 `default_strategy = playwright_ai` 的来源，不应先尝试 `http`。
- 对于华为、腾讯、阿里等复杂来源，来源创建或转正时应默认写入 `fetch_mode = playwright_ai`。

### 任务结果规则

任务状态不能只看是否写入 raw job，还必须看质量结果。

- 只要至少有 1 条 `valid_candidate` 成功保存，抓取任务可标记为成功，但摘要必须展示其他失败和低置信计数。
- 如果没有 `valid_candidate`，但有 `needs_ai_crawl`，基础策略任务应标记为失败或需要升级，错误原因建议为 `basic_fetch_low_confidence_requires_playwright_ai`。
- 如果全部是 `invalid_non_job`，错误原因建议为 `only_non_job_content_found`。
- 如果全部是 `parse_failed`，错误原因建议为 `no_valid_job_candidate_found`。
- 低置信 raw job 可以保留，但不能让任务看起来完成了可用职位抓取。

## 来源 Metadata

推荐 metadata 结构：

```json
{
  "fetch_mode": "playwright_ai",
  "company_name": "Huawei",
  "site_complexity": "dynamic_spa",
  "default_strategy": "playwright_ai",
  "allow_company_inheritance": true,
  "requires_location": true,
  "quality_policy": "strict",
  "known_non_job_patterns": ["隐私政策", "服务条款"],
  "navigation_hints": {
    "job_entry_texts": ["查看岗位", "搜索职位"],
    "detail_entry_texts": ["职位详情", "查看详情"]
  }
}
```

复杂公司招聘站的默认建议：

```json
{
  "fetch_mode": "playwright_ai",
  "quality_policy": "strict",
  "allow_company_inheritance": true,
  "requires_location": true
}
```

## 后端模块

### 新模块：`backend/app/jobs/quality.py`

职责：

- 评估原始候选的字段完整性。
- 识别非岗位页面。
- 在允许时从来源 metadata 继承 `company`。
- 在来源策略要求时强制要求 `location`。
- 返回质量状态、分数、缺失字段、非岗位信号和推荐下一步动作。

候选 API：

```python
def evaluate_raw_job_candidate(payload: dict, source_metadata: dict) -> JobQualityResult:
    ...
```

### 抓取链路改造

`crawl_job_source` 应当：

- 在 upsert 前评估每个抽取到的详情 payload。
- 将质量 metadata 写入 `raw_payload`。
- 将低置信基础策略结果视为失败或升级，而不是成功。
- 在任务输出摘要中包含质量计数。
- 保留 AI 抓取和渲染子页面遍历的诊断信息。

### 标准化链路改造

`standardize_raw_job` 应当：

- 拒绝 `invalid_non_job`。
- 拒绝 `low_confidence`。
- 拒绝 `needs_ai_crawl`。
- 拒绝 `parse_failed`。
- 拒绝缺少 `location` 的原始职位。
- 允许继承得到的 `company`。
- 当 `description` 或 `requirements` 任意一个有效时允许转正。

标准化准入表：

| raw quality status | 是否允许标准化 | 拒绝原因 |
| --- | --- | --- |
| `valid_candidate` | 是 | - |
| `needs_ai_crawl` | 否 | `raw_job_requires_ai_crawl` |
| `low_confidence` | 否 | `raw_job_low_confidence` |
| `invalid_non_job` | 否 | `raw_job_invalid_non_job` |
| `parse_failed` | 否 | `raw_job_parse_failed` |
| 缺少 quality | 否，除非兼容模式开启 | `raw_job_quality_missing` |

兼容策略：

- 第一阶段可以对历史 raw jobs 启用临时兼容模式，在标准化前即时运行 `evaluate_raw_job_candidate`。
- 新抓取产生的 raw jobs 必须携带 quality metadata。
- 当历史 raw job 缺少 quality 且即时评估失败时，不能转正。

## 前端诊断

来源详情页应展示：

- 当前使用策略。
- 最近抓取状态。
- 最近质量摘要。
- 已访问页面数量。
- 已访问页面 URL。
- 子页面数量。
- 抽取候选数量。
- 有效候选数量。
- 低置信数量。
- 非岗位无效数量。
- 缺失的必需字段。
- 推荐下一步动作。

示例摘要：

```json
{
  "strategy": "playwright_ai",
  "visited_page_count": 9,
  "candidate_count": 80,
  "valid_candidate_count": 64,
  "low_confidence_count": 14,
  "invalid_non_job_count": 2,
  "recommended_next_action": "standardize_valid_candidates"
}
```

### 前端数据来源

前端诊断字段应优先来自已有任务和 raw job 数据，避免为了第一阶段引入过多新表。

- 来源最近任务状态：来自 `TaskRun.status`、`TaskRun.error_reason`、`TaskRun.output_summary`。
- 抓取策略：来自 `JobSource.source_metadata.fetch_mode` 或任务 `output_summary.strategy`。
- 访问页面诊断：来自 `TaskRun.output_summary.visited_page_urls`、`visited_page_count`、`child_page_urls`、`child_page_count`。
- 质量统计：来自 `TaskRun.output_summary.quality_counts`。
- 单条 raw job 质量：来自 `RawJob.raw_payload.quality`。
- 推荐下一步动作：优先来自 `TaskRun.output_summary.recommended_next_action`，其次从 raw job quality 聚合得到。

建议任务摘要结构：

```json
{
  "strategy": "playwright_ai",
  "raw_jobs_created": 10,
  "raw_jobs_updated": 70,
  "quality_counts": {
    "valid_candidate": 64,
    "needs_ai_crawl": 0,
    "low_confidence": 14,
    "invalid_non_job": 2,
    "parse_failed": 0
  },
  "recommended_next_action": "standardize_valid_candidates",
  "blocking_reasons": ["missing_location"],
  "visited_page_count": 9,
  "child_page_count": 8
}
```

### API 响应建议

来源详情接口或 dev/operator 接口应返回聚合后的诊断字段：

- `latest_task_status`
- `latest_task_error`
- `latest_strategy`
- `latest_quality_counts`
- `latest_recommended_next_action`
- `recent_raw_jobs_count`
- `recent_valid_candidates_count`
- `recent_blocked_candidates_count`

这样前端不需要自己扫描所有 raw jobs 才能给运营人员展示结论。

## 实施计划

1. 新增 `quality.py`，实现基于规则的职位候选质量评估。
2. 为有效岗位、缺少地点、继承公司、只有 requirements、隐私政策、导航卡片、分类入口卡片添加单元测试。
3. 在抓取链路中接入质量评估，并在 raw job upsert 前执行。
4. 为 `http` 和普通 `playwright` 添加严格成功限制。
5. 将质量 metadata 存入 `raw_payload`。
6. 在任务输出摘要中增加质量状态计数。
7. 阻止无效或低置信 raw job 进入标准化。
8. 让复杂公司招聘来源默认使用 `playwright_ai`。
9. 在前端来源详情页增加质量诊断展示。
10. 为类似华为、腾讯的动态页面添加回归测试。

## 测试矩阵

### 质量评估单元测试

- 完整职位：有标题、URL、公司、地点、职责或要求，结果为 `valid_candidate`。
- 公司继承：payload 缺少公司，但 metadata 提供 `company_name` 且允许继承，结果为 `valid_candidate`。
- 缺少地点：结果为 `low_confidence`，阻断原因为 `missing_location`。
- 只有 requirements：缺少 description 但 requirements 有效，结果为 `valid_candidate`。
- 隐私政策：结果为 `invalid_non_job`。
- 服务条款：结果为 `invalid_non_job`。
- 分类入口卡片：例如 `技术类 / 查看岗位`，结果为 `invalid_non_job` 或 `needs_ai_crawl`。
- 过短文本：只有标题和极短正文，结果为 `low_confidence`。

### 抓取链路测试

- HTTP 抽到完整职位时任务成功。
- HTTP 抽到隐私政策时任务失败，且不进入正式职位。
- HTTP 抽到缺地点职位时不能标记为完整成功。
- 普通 Playwright 抽到导航卡片时不能成功。
- `playwright_ai` 抽到多个职位时写入 quality counts。
- 全部候选为 `needs_ai_crawl` 时输出 `retry_with_playwright_ai`。

### 标准化链路测试

- `valid_candidate` 可以标准化。
- `low_confidence` 被拒绝。
- `needs_ai_crawl` 被拒绝。
- `invalid_non_job` 被拒绝。
- 缺少 quality 的历史 raw job 会即时评估；评估失败时拒绝。
- 继承公司和有效 requirements-only 职位可以转正。

### 前端测试

- 来源详情页展示质量计数。
- 来源详情页展示推荐下一步动作。
- 低置信基础抓取结果显示“需要智能抓取”，而不是“成功完成”。
- 单条 raw job 可以看到质量状态和阻断原因。

## 验收标准

- 隐私政策和服务条款页面不能转为正式职位。
- 导航卡片和分类入口卡片不能转为正式职位。
- 缺少地点的职位不能转为正式职位。
- 继承了公司名称且其他必需字段通过的职位可以转为正式职位。
- 缺少 `description` 但有有效 `requirements` 的职位可以转为正式职位。
- 当所有候选都是低置信时，HTTP 和普通 Playwright 不能把抓取任务标记为成功。
- 复杂公司招聘来源默认使用 `playwright_ai`。
- raw job 保留质量 metadata 和推荐下一步动作。
- 前端来源详情页展示质量状态和抓取诊断。

## 风险

- 基于规则的非岗位识别可能误拒绝格式特殊但真实有效的岗位页面。
- AI / 浏览器抽取会更慢，成本也更高。
- 某些网站即使使用通用 Playwright AI，也仍然需要来源专用适配器。
- 现有 raw jobs 在进入标准化前可能需要回填或重新评估质量。
- 严格要求地点可能降低远程岗位或全球岗位的召回率。

## 建议后续 Issue

- 新增 raw job 质量评估器。
- 强制基础策略成功规则。
- 阻止低置信数据标准化。
- 增加复杂站点策略选择默认值。
- 增加来源详情页质量诊断。
- 增加华为 / 腾讯适配器提示。
