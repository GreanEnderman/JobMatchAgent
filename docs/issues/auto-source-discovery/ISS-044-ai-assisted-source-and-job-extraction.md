# ISS-044 预留并接入 AI 辅助来源识别与字段抽取

## 1. 目标

在混合抓取管线稳定后，引入 AI 辅助能力，用于判断页面是否为职位来源、识别职位链接、从弱结构页面抽取职位字段，并通过强校验控制风险。

## 2. 背景

纯规则抓取无法通用于所有网站。AI 可以提升未知页面的泛化能力，但输出不应直接可信，必须通过 schema 校验、置信度和人工审核兜底。

## 3. 范围内

1. 定义 AI source classifier 接口。
2. 定义 AI link extraction 接口。
3. 定义 AI detail extraction 接口。
4. 输出必须通过 Pydantic schema 或等价 schema 校验。
5. AI 结果写入候选验证或抓取过程的 metadata。
6. 增加成本、失败、超时和降级处理。
7. 增加离线 mock 测试。

## 4. 范围外

1. 不让 AI 绕过登录、验证码或反爬限制。
2. 不让 AI 输出直接创建正式 `JobSource`。
3. 不让 AI 输出直接进入 `Job` 标准职位库。
4. 不替代现有 JD 解析质量校验。
5. 不要求首版覆盖所有网站。

## 5. AI 能力边界

建议三个接口：

1. `classify_source_page(page_text, url)`：判断页面是否像职位来源，输出来源类型、置信度和理由。
2. `extract_job_links(page_text, links, url)`：从页面链接中选择疑似职位详情链接。
3. `extract_raw_job_fields(page_text, url)`：从详情页文本提取 `raw_title`、`raw_company`、`raw_location`、`raw_description`、`raw_apply_method`。

## 6. 风险控制

1. AI 输出必须 schema 校验。
2. 关键字段缺失时标记低置信，不写入正式标准职位。
3. AI 失败时回退到规则或结构化数据结果。
4. 记录调用摘要、耗时、失败原因和输出置信度。
5. 对同一页面结果可缓存，避免重复调用。

## 7. 依赖

1. `ISS-041`：混合抓取管线。
2. `ISS-043`：质量评分与健康度治理。

## 8. 工具升级说明

本 issue 属于后续增强，不属于 `ISS-036` 到 `ISS-039` 的最小闭环。

后续可评估：

1. `Crawl4AI`：用于生成 LLM-friendly markdown、结构化抽取输入和浏览器辅助抓取。
2. `Firecrawl`：用于将页面转换为 markdown、HTML 或结构化 JSON，可作为外部服务或自托管适配器评估。
3. `ScrapeGraphAI`：用于实验性图式 AI 抽取，但必须先验证输出稳定性和测试替身可控性。
4. OpenAI Responses API 或等价 LLM provider：用于页面分类、职位链接筛选和详情字段抽取。

升级要求：

1. AI 工具只能作为可插拔 adapter，不得替换现有规则、结构化数据和人工审核链路。
2. AI 输出必须通过 schema 校验和置信度阈值。
3. AI 结果不得直接创建正式 `JobSource`，不得直接写入标准 `Job`。
4. AI 调用必须记录 provider、model、输入摘要、耗时、失败原因、置信度和降级路径。
5. 测试必须使用 mock client，不依赖真实模型调用。

## 9. 验收标准

1. AI classifier 可以对 fixture 页面输出结构化分类结果。
2. AI link extraction 可以从 fixture 链接列表中选出职位详情链接。
3. AI detail extraction 的输出通过 schema 校验。
4. AI 输出低置信或字段缺失时，不会直接污染正式职位库。
5. AI 调用失败时任务有明确降级路径。
6. 测试使用 mock client，不依赖真实外部模型调用。
