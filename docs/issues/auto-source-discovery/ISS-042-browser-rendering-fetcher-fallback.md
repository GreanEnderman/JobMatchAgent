# ISS-042 增加浏览器渲染抓取兜底能力

## 1. 目标

为动态渲染页面提供更稳定的浏览器渲染抓取能力，并作为混合抓取管线中的兜底 fetcher。

## 2. 背景

很多招聘页面依赖前端渲染、懒加载或客户端路由。仅用 `httpx` 可能拿不到职位列表或详情正文。现有设计已经提到 `Playwright`，但需要更明确的生命周期、超时、资源释放和测试策略。

## 3. 范围内

1. 实现 `PlaywrightFetcher`。
2. 支持等待页面加载完成或指定 selector 出现。
3. 支持超时和错误摘要。
4. 支持从渲染后 DOM 提取正文和链接。
5. 将 `fetch_mode = playwright` 接入混合抓取管线。
6. 补充 mock 或 fixture 测试，避免依赖真实外站。

## 4. 范围外

1. 不处理登录、验证码、付费内容和反爬绕过。
2. 不实现浏览器会话持久化。
3. 不做代理池。
4. 不接入 AI。
5. 不修改候选来源审核页面。

## 5. 配置建议

`source_metadata` 可支持：

```json
{
  "fetch_mode": "playwright",
  "list_url": "https://example.com/jobs",
  "wait_selector": ".job-list",
  "timeout_ms": 15000,
  "job_link_pattern": "/jobs/"
}
```

## 6. 失败处理

1. 浏览器启动失败：任务失败并记录 `browser_start_failed`。
2. 页面超时：当前页面失败并记录 `page_timeout`。
3. selector 未出现：当前页面失败或降级到 DOM 全文提取。
4. 单个详情页失败不应中断整个来源抓取。

## 7. 依赖

1. `ISS-041`：混合抓取管线。

## 8. 工具要求

本 issue 进入实现时引入并完成 `Playwright` 兜底 fetcher 接入。

实现要求：

1. `Playwright` 只能作为 `fetch_mode = playwright` 或验证任务明确需要渲染时的兜底能力。
2. 默认静态页面仍优先使用 `httpx`，避免所有来源都走浏览器导致成本和稳定性问题。
3. 浏览器生命周期、页面超时、资源释放必须有测试或可验证替身。
4. 不实现登录态、验证码处理、代理池或反爬绕过。

## 9. 验收标准

1. `fetch_mode = playwright` 的来源可以走浏览器 fetcher。
2. 页面超时和 selector 缺失有明确错误摘要。
3. 浏览器资源在成功和失败路径都能释放。
4. 单个详情页渲染失败时，任务继续处理其他链接。
5. 测试覆盖成功、超时、selector 缺失、资源释放。
