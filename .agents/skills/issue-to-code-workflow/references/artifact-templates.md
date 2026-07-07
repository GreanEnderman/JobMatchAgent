# Issue To Code Workflow Artifact Templates

All artifact prose should be written in Chinese by default. Keep issue IDs, paths, API routes, field names, model names, function names, commands, and code snippets in English.

## Step 1 Issue Brief Template

```markdown
# <ISSUE-ID> <Issue Title> Issue Brief

## 来源引用

- `docs/base/Issues.md`
- `docs/base/PRD.md`
- `docs/base/ModuleRequirements.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`

## 问题说明

...

## 价值

...

## 范围内

1. ...

## 范围外

1. ...

## 依赖

1. ...

## 验收标准

1. ...

## 风险与未决问题

1. ...

## 推荐下一步

...
```

## Step 2 Technical Design Template

```markdown
# <ISSUE-ID> <Issue Title> Technical Design

## 已批准范围摘要

...

## 影响模块

1. ...

## 数据模型变更

...

## API 变更

...

## 前端变更

...

## 异步任务变更

...

## AI 能力变更

...

## 权限与状态流转

...

## 错误处理

...

## 可观测性与审计

...

## 测试计划

1. ...

## 实现清单

1. ...

## 剩余风险

1. ...
```

## Bootstrap Decision Template

Use this template for engineering bootstrap issues such as project initialization, repository structure, base dependency setup, environment configuration, or CI skeleton work. Save it under `docs/issue-workflow/02-technical-designs/<issue-id>-bootstrap-decision.md`.

```markdown
# <ISSUE-ID> <Issue Title> Bootstrap Decision

## 来源引用

- `docs/base/Issues.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`

## 决策目标

...

## 初始化范围

1. ...

## 暂不处理范围

1. ...

## 目录与工程结构

...

## 基础配置

...

## 依赖与版本原则

...

## 环境变量与本地启动

...

## 验证命令

1. `...`

## 验收标准

1. ...

## 后续衔接 Issue

1. ...
```

## Foundation Design Template

Use this template for cross-cutting foundation issues such as auth, audit logging, permission boundaries, observability, common error handling, or platform integration contracts. Save it under `docs/issue-workflow/02-technical-designs/<issue-id>-foundation-design.md`.

```markdown
# <ISSUE-ID> <Issue Title> Foundation Design

## 来源引用

- `docs/base/Issues.md`
- `docs/base/Architecture.md`
- `docs/base/TechSelection.md`

## 基础能力目标

...

## 适用模块

1. ...

## 不适用模块

1. ...

## 核心规则

1. ...

## 数据与接口约束

...

## 权限与边界

...

## 失败处理

...

## 可观测性与审计

...

## 测试与验证

1. ...

## 验收标准

1. ...

## 后续复用方式

...
```

## Boundary Note Template

Use this template for boundary reservation or future integration issues that should clarify contracts but should not trigger implementation by default. Save it under `docs/issue-workflow/02-technical-designs/<issue-id>-boundary-note.md`.

```markdown
# <ISSUE-ID> <Issue Title> Boundary Note

## 来源引用

- `docs/base/Issues.md`
- `docs/base/Architecture.md`
- `docs/base/ModuleRequirements.md`

## 边界说明

...

## 当前项目负责

1. ...

## 当前项目不负责

1. ...

## 预留数据

...

## 预留接口

...

## 对外依赖假设

1. ...

## 不进入实现的原因

...

## 触发重新评估的条件

1. ...

## 验收标准

1. ...
```
