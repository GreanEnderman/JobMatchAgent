---
name: issue-to-code-workflow
description: Convert selected product or engineering issues into code-ready implementation work through a gated workflow. Use when the user asks to move from issue/backlog/task requirements to implementation, asks what steps are needed before coding, asks to produce issue briefs or technical designs, or wants a controlled issue-to-code process with explicit user approval between steps.
---

# Issue To Code Workflow

## Overview

Use this skill to move one or more issues from backlog text to code output in a controlled sequence. The workflow is intentionally gated: complete one step, write its artifact, stop, and wait for explicit user approval before starting the next step.

## Required Output Directories

Create these directories in the current workspace before producing artifacts:

```text
docs/issue-workflow/01-issue-briefs/
docs/issue-workflow/02-technical-designs/
docs/issue-workflow/03-implementation-plans/
```

Use them as follows:

1. Step 1 artifacts go in `docs/issue-workflow/01-issue-briefs/`.
2. Step 2 artifacts go in `docs/issue-workflow/02-technical-designs/`.
3. Step 3 implementation plans go in `docs/issue-workflow/03-implementation-plans/`.
4. Later implementation artifacts normally live in code, tests, commits, or issue comments; create additional directories only if the user asks.

## Language Rule

Write workflow artifacts in Chinese by default.

Keep these items in English when they are identifiers or technical literals:

1. Issue IDs, such as `ISS-001`.
2. File paths.
3. API routes.
4. Data model names.
5. Field names.
6. Function names.
7. Commands.
8. Code snippets.

Use bilingual wording only when it improves implementation clarity, for example `推荐结果 Recommendation`.

## Approval Gate Rule

After each workflow step:

1. Save the artifact for that step.
2. Summarize what was produced.
3. Ask the user for approval to continue.
4. Stop work until the user explicitly approves the next step.

Do not proceed to the next step automatically, even if the next step is obvious.

Approval examples that allow continuing:

```text
继续
批准
可以进入下一步
approve
go ahead
```

If the user requests changes, revise the current step artifact and ask for approval again.

## Issue Type Decision

Before producing artifacts, classify the selected issue. Use the issue title, module, dependencies, and acceptance criteria.

| Issue Type | Examples | Workflow Variant |
| --- | --- | --- |
| Standard business feature | CRUD, pages, user workflows, enterprise publishing | Standard gated workflow |
| Data pipeline or async task | crawling, parsing, cleaning, dedupe, recommendation jobs, reminders | Standard gated workflow with stronger failure handling and audit design |
| Data model or foundation model | schema, roles, schools, notification model, company model | Lightweight brief, full technical design |
| Engineering bootstrap | project initialization, tooling, env setup | Bootstrap workflow |
| Cross-cutting foundation | logging, audit, test fixtures, metrics foundation | Foundation workflow |
| Boundary reservation or future integration | WeChat boundary, future-only interface, non-MVP planning | Boundary workflow |

If the issue type is ambiguous, state the inferred type and proceed with the conservative variant. Ask only if choosing the wrong variant would cause code edits outside the approved scope.

## Workflow Variants

### Variant A: Standard Gated Workflow

Use for standard business features and data pipeline issues.

Steps:

1. Step 1 Issue Brief.
2. Wait for approval.
3. Step 2 Technical Design.
4. Wait for approval.
5. Step 3 Implementation Plan.
6. Wait for approval.
7. Step 4 Code Implementation.
8. Step 5 Verification.
9. Step 6 Handoff.

For data pipeline or async task issues, Step 2 must emphasize:

1. Task trigger.
2. Input and output records.
3. Retry behavior.
4. Failure states.
5. Idempotency.
6. Audit logs.
7. Manual recovery path.

### Variant B: Data Model / Foundation Model Workflow

Use for issues whose main output is schema, model, status, permission, or state foundation.

Steps:

1. Write a concise Step 1 Issue Brief.
2. Wait for approval.
3. Write Step 2 Technical Design with detailed data model, migration, constraints, indexes, state transitions, and compatibility notes.
4. Wait for approval.
5. Continue with implementation only after approval.

The Step 1 brief may be shorter than a standard business feature brief.

### Variant C: Bootstrap Workflow

Use for engineering initialization issues such as `ISS-001`.

Skip Step 1 unless the user explicitly asks for it.

Create a technical decision artifact in:

```text
docs/issue-workflow/02-technical-designs/<issue-id>-bootstrap-decision.md
```

Include:

1. Repository structure.
2. Frontend and backend placement.
3. Package and dependency management choices.
4. Environment variables.
5. Local development commands.
6. Health checks.
7. Lint, format, test commands.
8. Non-goals.
9. Verification path.

Stop after the bootstrap decision artifact and ask for approval before creating or editing project code.

### Variant D: Cross-Cutting Foundation Workflow

Use for logging, audit, metrics foundation, test fixtures, or other horizontal infrastructure issues.

Create a technical design artifact in:

```text
docs/issue-workflow/02-technical-designs/<issue-id>-foundation-design.md
```

Include:

1. Systems affected.
2. Events, logs, or fixtures covered.
3. Minimum viable scope.
4. Rollout order.
5. How future issues consume this foundation.
6. Test and verification strategy.

Stop after the artifact and ask for approval before implementation. If the issue is broad, recommend splitting implementation into smaller follow-up issues.

### Variant E: Boundary Workflow

Use for future-only integrations or boundary reservations such as `ISS-035`.

Do not enter code implementation by default.

Create a boundary note in:

```text
docs/issue-workflow/02-technical-designs/<issue-id>-boundary-note.md
```

Include:

1. Boundary being reserved.
2. Current non-goals.
3. Data fields or interfaces to reserve, if any.
4. Conditions required before implementation.
5. Risks if implemented too early.
6. Recommendation: document only, or create a smaller concrete implementation issue.

Stop after the boundary note and ask whether the user wants a concrete implementation issue.

## Standard Workflow

### Step 1: Issue Brief

Turn the selected issue into a precise implementation brief.

Save the artifact to:

```text
docs/issue-workflow/01-issue-briefs/<issue-id>-brief.md
```

Include:

1. Issue ID and title.
2. Source references, such as `docs/base/Issues.md`, PRD, architecture, module requirements, or technical selection docs.
3. Problem statement.
4. User or system value.
5. In scope.
6. Out of scope.
7. Dependencies.
8. Acceptance criteria.
9. Risks and open questions.
10. Recommended next step.

Stop after writing the brief and ask for approval before Step 2.

### Step 2: Technical Design

Convert the approved issue brief into a code-ready technical design.

Save the artifact to:

```text
docs/issue-workflow/02-technical-designs/<issue-id>-technical-design.md
```

Include:

1. Issue ID and title.
2. Approved scope summary.
3. Affected modules.
4. Data model changes.
5. API changes.
6. Frontend changes.
7. Async task changes.
8. AI capability changes, if any.
9. Permissions and state transitions.
10. Error handling.
11. Observability and audit requirements.
12. Test plan.
13. Implementation checklist.
14. Remaining risks.

Stop after writing the technical design and ask for approval before Step 3.

### Step 3: Implementation Plan

Break the approved technical design into concrete coding tasks.

Save the artifact to:

```text
docs/issue-workflow/03-implementation-plans/<issue-id>-implementation-plan.md
```

Include:

1. Files or modules likely to change.
2. Build order.
3. Data migration order.
4. API implementation order.
5. Frontend implementation order.
6. Test implementation order.
7. Manual verification path.

Prefer a structured plan with short numbered lists under clear sections. Do not reduce the implementation plan to a pure todo list; it should preserve sequencing, constraints, migration strategy, verification strategy, and risks.

Stop after the plan and ask for approval before editing code.

### Step 4: Code Implementation

Implement only the approved scope.

Before editing code, derive a short 5-8 item execution checklist from the approved implementation plan and share it in the conversation. Use the checklist to sequence implementation and progress updates.

Do not archive this short execution checklist by default. Archive it only when the user asks, the task will span sessions, multiple agents need handoff, or the checklist contains important branching decisions or ownership splits.

If archived, save it to:

```text
docs/issue-workflow/03-implementation-plans/<issue-id>-execution-checklist.md
```

Rules:

1. Keep changes scoped to the selected issue.
2. Do not implement future issues unless explicitly approved.
3. Prefer existing project patterns.
4. Keep data, service, API, UI, and task boundaries clear.
5. If a dependency issue is incomplete, stop and report the blocker.

### Step 5: Verification

Verify against the approved acceptance criteria and technical design.

Run relevant checks, such as:

1. Unit tests.
2. API tests.
3. Integration tests.
4. Frontend checks.
5. Type checks.
6. Lint.
7. Manual verification paths.

If verification fails, fix and re-run relevant checks before reporting completion.

### Step 6: Handoff

Prepare a concise completion summary.

Include:

1. Issue ID.
2. Changed files.
3. Implemented behavior.
4. Verification performed.
5. Known gaps or risks.
6. Follow-up issues, if any.

## Artifact Templates

Use `references/artifact-templates.md` for concise templates when creating artifacts.

## Scope Control

When multiple issues are selected, process them in dependency order. If issues are independent, the user may approve batching Step 1 briefs, but Step 2 and later should still preserve per-issue artifacts.

Never collapse issue brief, technical design, and implementation into one step unless the user explicitly overrides the gate rule.
