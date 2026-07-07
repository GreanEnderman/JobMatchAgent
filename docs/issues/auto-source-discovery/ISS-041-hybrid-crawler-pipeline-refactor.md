# ISS-041 重构采集器为混合抓取管线

## 1. 目标

将现有采集实现重构为清晰的混合抓取管线，为后续规则、结构化数据、浏览器渲染、AI 辅助抽取提供可扩展边界。

## 2. 背景

现有 `backend/app/jobs/crawling.py` 已具备最小单来源抓取能力。随着自动来源发现和验证上线，采集策略会变多。如果继续把所有逻辑堆在一个模块里，后续维护成本会快速上升。

## 3. 范围内

1. 抽象 `Fetcher`：负责拿到页面内容。
2. 抽象 `LinkExtractor`：负责从列表页提取候选职位链接。
3. 抽象 `DetailExtractor`：负责从详情页提取原始字段。
4. 抽象 `CrawlerPipeline`：编排列表抓取、链接提取、详情抓取、`RawJob` upsert。
5. 保持现有 `POST /dev/job-sources/{source_id}/crawl` 行为兼容。
6. 保持现有测试通过，并补充管线级单元测试。

## 4. 范围外

1. 不新增 AI 能力。
2. 不新增真实外部依赖。
3. 不改变 `RawJob` 表结构。
4. 不改变运营页面。
5. 不实现自动来源发现。

## 5. 建议模块边界

建议拆分：

```text
backend/app/jobs/crawling.py          # 任务入口与编排兼容层
backend/app/jobs/crawler_pipeline.py  # 新管线编排
backend/app/jobs/fetchers.py          # http/playwright fetcher
backend/app/jobs/link_extractors.py   # 规则/结构化链接提取
backend/app/jobs/detail_extractors.py # 规则/结构化详情提取
backend/app/jobs/crawler_types.py     # dataclass / protocol
```

## 6. 兼容要求

1. 原有手动触发 API 不变。
2. 原有 `source_metadata` 的字段语义不变。
3. 原有 `RawJob` upsert 策略不变。
4. 原有任务事件语义不变，只允许补充更细阶段事件。

## 7. 工具策略

本 issue 的重点是重构当前采集边界，不要求切换到大型爬虫框架。

本阶段继续使用：

1. `httpx`：静态页面请求。
2. `selectolax`：HTML 解析和规则提取。
3. `trafilatura`：正文抽取。
4. `extruct`：结构化数据抽取。
5. 现有 `Redis + RQ`：任务派发和执行。

后续升级评估：

1. `Scrapy`：当来源数量明显上升，需要更成熟的 crawl scheduler、dupefilter、middleware、pipeline 时评估。
2. `Crawlee`：当需要统一 HTTP crawler、browser crawler、队列和自动重试策略时评估。

本 issue 不直接引入 `Scrapy` 或 `Crawlee`，但抽象出的 `Fetcher`、`LinkExtractor`、`DetailExtractor` 应允许未来把它们作为底层实现替换进去。

## 8. 依赖

1. `ISS-005`：现有采集任务。
2. `ISS-038`：候选验证任务对部分抓取能力的复用需求。

## 9. 验收标准

1. 现有采集 API 测试全部通过。
2. 现有采集 service 测试全部通过。
3. 管线模块有独立测试覆盖成功、单详情失败、无链接、重复 URL。
4. 新模块边界清楚，验证任务可以复用 `Fetcher` 或 `LinkExtractor`，但不会写入 `RawJob`。
5. 没有改变现有前端访问路径和接口响应结构。
6. 技术设计中明确说明暂不引入 `Scrapy` / `Crawlee`，并保留未来适配边界。
