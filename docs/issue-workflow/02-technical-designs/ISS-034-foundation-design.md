# ISS-034 Foundation Design：建立基础测试与验收数据集

## 1. Issue 信息

- Issue ID：`ISS-034`
- 标题：建立基础测试与验收数据集
- 类型：Cross-cutting foundation
- 依赖：`ISS-001`、`ISS-002`
- 来源：
  - `docs/base/Issues.md`
  - `docs/base/Architecture.md`
  - `docs/base/TechSelection.md`
  - `docs/issue-workflow/02-technical-designs/ISS-001-bootstrap-decision.md`
  - `docs/issue-workflow/02-technical-designs/ISS-002-technical-design.md`

## 2. 设计目标

为职位采集、职位清洗、推荐候选筛选和页面基础功能建立一套可重复加载、可脱离真实外部依赖、可直接被单元测试和基础集成测试消费的验证数据底座。

本 issue 解决的不是单个业务功能，而是后续多个 issue 的“测试起跑线”问题：

1. 后端已有 `pytest` 基础，但缺少统一 fixture 数据集。
2. 前端已有最小 smoke test，但还没有围绕业务样例数据的页面验证方式。
3. 采集、清洗、推荐相关 issue 尚未全部落地，如果不先建立标准样例，后续实现容易各自定义测试数据，导致规则漂移。
4. 验收标准明确要求覆盖高匹配、低匹配、已截止、重复职位，这要求测试数据从一开始就具备可推导、可断言的结构。

本 issue 只建立测试基础设施、测试样例和最小验证回路，不实现真实采集器、清洗算法、推荐排序算法或完整前端业务页。

## 3. 当前基础与缺口

### 3.1 当前已有基础

1. `backend/` 已配置 `pytest`，并存在模型、配置、API、observability 等测试。
2. `frontend/` 已有 `npm run test`，当前通过 `node tests/home.test.mjs` 执行最小 smoke test。
3. `ISS-002` 已建立 `School`、`StudentAccount`、`JobSource`、`RawJob`、`Job`、`StudentPreference`、`StudentProfile`、`Recommendation` 等基础模型。
4. 当前模型中已经预留了推荐筛选所需的关键字段：
   - `Job.status`
   - `Job.quality_status`
   - `Job.deadline`
   - `Job.duplicate_of_job_id`
   - `StudentPreference.target_cities`
   - `StudentPreference.target_job_types`
   - `StudentProfile.skills`

### 3.2 当前主要缺口

1. 没有集中管理的试点学校、学生画像、`RawJob`、标准职位样例。
2. 没有“同一批数据可同时服务单元测试和基础集成测试”的 fixture 入口。
3. 没有用于采集测试的本地 fixture 页面或原始 payload 样例。
4. 没有围绕“已截止”和“重复职位不得进入推荐候选”的标准断言数据。
5. 前端测试仍停留在静态文本 smoke test，尚未和真实业务样例建立联系。

## 4. 系统范围与受影响模块

### 4.1 后端模块

- `backend/tests/`
- `backend/app/models/`
- 后续会新增的 `backend/app/jobs/` 清洗逻辑
- 后续会新增的 `backend/app/recommendations/` 候选筛选逻辑

### 4.2 前端模块

- `frontend/tests/`
- `frontend/app/`

### 4.3 测试数据资产

- `backend/tests/fixtures/`
- 可选的 `frontend/tests/fixtures/`
- 共享 JSON / Python factory / fixture loader

## 5. 最小可交付范围

本 issue 的最小可交付范围限定为以下 6 类能力：

1. 试点学校 fixture。
2. 学生样例画像与偏好 fixture。
3. `RawJob` 样例 fixture。
4. 标准职位样例 fixture。
5. 推荐测试案例 fixture。
6. 基于这些 fixture 的后端单元测试、后端基础集成测试、前端基础页面测试。

不在本 issue 内实现：

1. 真实外部网站采集。
2. 真实数据库批量 seed CLI。
3. 完整职位清洗引擎。
4. 完整推荐排序与解释生成。
5. 复杂浏览器端交互测试框架。
6. E2E 测试环境编排。

## 6. 设计原则

1. **同源数据**：同一批样例数据优先同时服务单元测试和集成测试，避免重复维护。
2. **可脱网**：采集测试不得依赖真实站点，必须使用本地 fixture 或内存 payload。
3. **低耦合**：fixture 不绑定具体实现细节，应表达业务事实而不是函数内部步骤。
4. **可扩展**：先覆盖 MVP 1-2 最关键链路，后续 `ISS-005`、`ISS-008`、`ISS-020`、`ISS-024` 继续复用。
5. **显式断言**：每个推荐案例都要能明确说出“为什么应进入”或“为什么应排除”。
6. **轻量前端方案**：在现有 `Next.js + React` 基础上优先采用不新增复杂基础设施的基础测试方式。

## 7. 数据集设计

## 7.1 试点学校 fixture

建议至少提供 2 所学校：

1. `Pilot University A`
   - 作为主试点学校
   - 供高匹配职位和目标学校职位使用
2. `Pilot University B`
   - 作为非目标学校或对照学校
   - 供学校筛选边界测试使用

用途：

1. 验证 `student_accounts.school_id` 绑定关系。
2. 验证 `job_target_schools` 定向学校筛选。
3. 为后续多学校扩展保留对照样本。

## 7.2 学生样例画像 fixture

建议至少提供 3 类学生样例：

1. `student_high_match`
   - 学校：`Pilot University A`
   - 目标城市：`Shanghai`
   - 目标岗位类型：`internship`
   - 技能：`SQL`、`Python`、`Excel`
   - 目标方向：数据分析 / 运营分析
2. `student_low_match`
   - 学校：`Pilot University A`
   - 目标城市：`Beijing`
   - 目标岗位类型：`fulltime`
   - 技能偏运营通识，不匹配数据岗位
3. `student_out_of_scope_school`
   - 学校：`Pilot University B`
   - 用于定向学校职位的排除测试

每个样例应同时具备：

1. `User`
2. `StudentAccount`
3. `StudentPreference`
4. `StudentProfile`

这样后续推荐链路无需在每个测试里重新拼装最小依赖。

## 7.3 `RawJob` 样例 fixture

建议至少提供 4 条 `RawJob` 样例：

1. `raw_job_high_match`
   - 来自 `school_job_board` 或 `company_careers`
   - 原始文本包含数据分析实习相关关键词
2. `raw_job_low_match`
   - 原始文本偏销售或不相关方向
3. `raw_job_closed`
   - 原始文本或附加字段可映射到已截止职位
4. `raw_job_duplicate_source`
   - 与高匹配职位在标题、公司、城市等高度相近，用于去重映射测试

每条 `RawJob` 样例至少包含：

1. `source_id`
2. `source_url`
3. `raw_title`
4. `raw_company`
5. `raw_location`
6. `raw_description`
7. `snapshot_text` 或 `raw_payload`

## 7.4 标准职位样例 fixture

建议至少提供 5 条 `Job` 样例：

1. `job_high_match_active`
   - `status=recruiting`
   - `quality_status=normal`
   - `job_type=internship`
   - 城市与技能都匹配
2. `job_low_match_active`
   - `status=recruiting`
   - `quality_status=normal`
   - 与 `student_high_match` 的城市、技能或岗位类型低匹配
3. `job_closed`
   - `status=closed` 或 `deadline` 早于当前测试时间
4. `job_duplicate_shadow`
   - `status=duplicate`
   - `duplicate_of_job_id` 指向主职位
5. `job_targeted_other_school`
   - 定向到 `Pilot University B`
   - 用于学校范围排除测试

这些职位样例需要与 `RawJob` 形成明确映射：

```text
JobSource -> RawJob -> Job.primary_raw_job_id
RawJob -> JobRawJobLink -> Job
```

## 7.5 推荐测试案例设计

推荐 fixture 不应只存“预期分数”，而应存“输入 + 预期结论 + 预期原因”。

建议至少覆盖 4 个标准案例：

1. `case_high_match_included`
   - 学生：`student_high_match`
   - 职位：`job_high_match_active`
   - 预期：进入候选集
   - 原因：城市、岗位类型、技能方向匹配
2. `case_low_match_deprioritized_or_excluded`
   - 学生：`student_high_match`
   - 职位：`job_low_match_active`
   - 预期：低匹配，不应被判为高优先级
   - 原因：方向或城市不匹配
3. `case_closed_excluded`
   - 学生：任一有效学生
   - 职位：`job_closed`
   - 预期：不得进入候选集
   - 原因：已截止
4. `case_duplicate_excluded`
   - 学生：任一有效学生
   - 职位：`job_duplicate_shadow`
   - 预期：不得进入候选集
   - 原因：重复职位

可选扩展案例：

1. `case_school_scope_excluded`
2. `case_quality_incomplete_excluded`
3. `case_remote_preference_mismatch`

## 8. Fixture 组织方式

建议采用“静态样例 + Python loader”的双层设计：

### 8.1 静态样例文件

建议目录：

```text
backend/tests/fixtures/datasets/
  schools.json
  students.json
  raw_jobs.json
  jobs.json
  recommendation_cases.json
```

优点：

1. 数据含义清晰，可读性高。
2. 后续产品或测试人员可直接审阅样例。
3. 便于前后端共用部分只读样例。

### 8.2 Python fixture loader

建议新增：

```text
backend/tests/conftest.py
backend/tests/fixtures/loader.py
backend/tests/fixtures/factories.py
```

职责划分：

1. `loader.py` 负责读取 JSON 并转换为 Python dict / dataclass。
2. `factories.py` 负责按模型结构生成 ORM 实例或纯领域对象。
3. `conftest.py` 暴露 `pilot_dataset`、`recommendation_cases`、`raw_job_samples` 等 pytest fixture。

这样可以同时支持：

1. 纯单元测试直接消费 dict / dataclass。
2. 基础集成测试消费 ORM 对象或内存数据库会话。

## 9. 后端测试设计

## 9.1 职位清洗规则单元测试

建议新增测试文件：

```text
backend/tests/test_job_cleaning_rules.py
```

覆盖方向：

1. 原始城市文本被规范到标准城市字段。
2. 原始岗位类型映射到 `JobType`。
3. 原始缺失字段导致 `quality_status=incomplete`。
4. 清洗输出能追溯到 `primary_raw_job_id`。

说明：

1. 本 issue 可先锁定样例与断言结构。
2. 如果清洗实现尚未存在，应先写面向预期接口的测试或最小辅助函数测试。

## 9.2 推荐候选筛选单元测试

建议新增测试文件：

```text
backend/tests/test_recommendation_candidate_filter.py
```

覆盖方向：

1. 高匹配职位进入候选集。
2. 低匹配职位被降级或排除。
3. `status=closed` 或截止时间已过的职位被排除。
4. `duplicate_of_job_id` 不为空或 `status=duplicate` 的职位被排除。
5. 定向到非学生所属学校的职位被排除。

验收重点：

1. “已截止不进入候选”
2. “重复职位不进入候选”

这两条必须是显式测试，不允许只通过间接断言覆盖。

## 9.3 基础集成测试

建议新增测试文件：

```text
backend/tests/test_pilot_dataset_integration.py
```

覆盖方向：

1. 一键 fixture 可成功加载最小学校、学生、`RawJob`、`Job` 数据。
2. ORM 关系正确：
   - `StudentAccount -> School`
   - `Job -> RawJob`
   - `JobTargetSchool -> School`
3. 推荐案例中的输入数据能被统一 loader 正常消费。

集成测试目标不是跑完整业务流程，而是证明“样例数据集可初始化、结构自洽、可被未来功能复用”。

## 10. 前端测试设计

鉴于当前前端仍是基础页面，建议本 issue 先采用“适合 Next.js、但保持轻量”的方案：

1. 继续保留 `node` 驱动测试入口。
2. 将测试从简单字符串匹配升级为围绕样例数据的页面渲染断言。
3. 如无必要，不在本 issue 引入复杂浏览器测试框架。

建议新增：

```text
frontend/tests/home.test.mjs
frontend/tests/fixtures/pilot-summary.json
```

覆盖方向：

1. 首页能渲染试点项目上下文。
2. 页面可展示基础模块状态或样例摘要。
3. 前端测试数据来源与后端样例命名保持一致，例如 `pilot school`、`sample jobs`、`recommendation cases`。

如果实现阶段发现需要组件级渲染能力，再在批准后小幅扩展测试工具，但默认先沿用当前轻量路径。

## 11. 采集测试设计

采集测试必须完全脱离真实外部网站。

建议采用两种 fixture：

1. 原始 payload fixture
   - 模拟 HTTP 抓取结果
   - 适合解析函数单元测试
2. 本地 HTML fixture
   - 存放简化职位列表页和详情页 HTML
   - 适合采集适配器或提取器测试

建议目录：

```text
backend/tests/fixtures/crawling/
  source_list_sample.html
  source_detail_sample.html
  source_payload_sample.json
```

这样后续 `ISS-005` 可以在不触网的前提下验证：

1. 页面提取
2. 原始文本保存
3. `RawJob` 结构映射

## 12. Rollout 顺序

建议实施顺序如下：

1. 定义样例数据 schema 和命名规范。
2. 落地 `schools`、`students`、`raw_jobs`、`jobs`、`recommendation_cases` 静态样例。
3. 编写后端 loader / pytest fixture。
4. 编写基础集成测试，验证样例能被一键加载。
5. 编写推荐候选筛选单元测试。
6. 编写职位清洗规则单元测试。
7. 将前端 smoke test 升级为基于样例摘要的基础页面测试。

原因：

1. 先固化数据，再写测试，避免测试反向塑形数据。
2. 先证明“数据能加载”，再证明“规则能消费”。
3. 前端测试放最后，确保页面展示使用的是已稳定命名的样例摘要。

## 13. 后续 issue 消费方式

### 13.1 `ISS-005` 原始职位采集

复用：

1. `backend/tests/fixtures/crawling/` 下的 HTML / payload 样例。
2. `raw_jobs.json` 的字段结构与断言。

### 13.2 `ISS-008` 职位清洗与标准化

复用：

1. `raw_job_high_match`
2. `raw_job_low_match`
3. `raw_job_closed`

并以 `jobs.json` 作为清洗输出对照。

### 13.3 `ISS-020` 推荐候选筛选

复用：

1. 学生偏好与画像样例。
2. 推荐案例中的预期纳入 / 排除结论。
3. 已截止、重复、学校不匹配等排除边界。

### 13.4 `ISS-024` 学生推荐页面

复用：

1. 前端样例摘要。
2. 高匹配 / 低匹配职位展示样本。
3. 空状态或过滤后状态的基础断言。

## 14. 测试与验收策略

### 14.1 自动化验证

后端应至少通过：

```text
cd backend
python -m pytest
```

前端应至少通过：

```text
cd frontend
npm run test
```

### 14.2 本 issue 对应验收映射

1. “测试数据可一键初始化或通过 fixture 加载”
   - 由 `conftest.py` fixture + 基础集成测试证明
2. “职位清洗规则有单元测试”
   - 由 `test_job_cleaning_rules.py` 证明
3. “推荐候选筛选有单元测试”
   - 由 `test_recommendation_candidate_filter.py` 证明
4. “已截止和重复职位不进入推荐候选的测试通过”
   - 由显式 case `case_closed_excluded`、`case_duplicate_excluded` 证明

### 14.3 手动验证

实现完成后，至少要能人工确认：

1. 一处 fixture 入口即可获得完整试点数据。
2. 高匹配与低匹配案例命名清晰可读。
3. 前后端测试不会触网。
4. 推荐排除断言不是隐式依赖排序结果，而是显式说明排除原因。

## 15. 风险与边界

1. 如果本 issue 直接绑定未来尚未落地的清洗 / 推荐实现细节，后续会频繁改 fixture；因此应优先描述业务事实，不写死内部算法过程。
2. 如果前端在本 issue 里引入过重测试框架，会放大初始化成本；应先满足基础页面验证，再按真实页面复杂度升级。
3. 如果样例只有“能通过”的 happy path，后续边界缺陷会长期漏检；因此必须从第一版就包含 `closed` 和 `duplicate` 负向样本。
4. 如果学校、学生、职位命名不稳定，前后端会各自维护样例副本；因此需要统一样例标识符。

## 16. 推荐下一步

本 foundation design 适合在批准后直接进入实现阶段，但应严格限制范围：

1. 先只建设 fixture、loader、基础测试，不顺手实现完整推荐算法。
2. 先让后端 pytest 和前端基础测试都能消费同一批命名稳定的样例。
3. 把“已截止”和“重复职位排除”作为首批硬验收用例优先落地。
