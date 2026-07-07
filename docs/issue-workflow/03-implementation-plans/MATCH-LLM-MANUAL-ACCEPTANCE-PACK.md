# MATCH LLM Manual Acceptance Pack

## 1. Purpose

This document centralizes the manual acceptance materials for the real `/match` flow when both preference parsing and resume parsing may use LLM.

Use this as the single source for:

1. backend env setup
2. frontend env setup
3. resume text
4. preference text
5. manual acceptance path
6. log-based validation criteria

## 2. Backend Env

Put the following into `backend/.env`:

```env
APP_ENV=local
DATABASE_URL=sqlite:///./jobmatch.db
ENABLED_ATS_PROVIDERS=greenhouse,ashby
JOB_SYNC_SOURCES=[{"provider":"greenhouse","name":"Anthropic","careers_url":"https://job-boards.greenhouse.io/anthropic","api":"https://boards-api.greenhouse.io/v1/boards/anthropic/jobs"},{"provider":"ashby","name":"Cohere","careers_url":"https://jobs.ashbyhq.com/cohere"}]

OPENAI_API_KEY=<your-real-key>
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-5.4-mini

PREFERENCE_PARSER_MODE=hybrid
RESUME_PARSER_MODE=hybrid
PREFERENCE_PARSER_TIMEOUT_SECONDS=10
PREFERENCE_PARSER_MAX_INPUT_CHARS=2000
RESUME_PARSER_MAX_INPUT_CHARS=4000
```

Mode notes:

1. `PREFERENCE_PARSER_MODE=rules` means preference parsing never calls LLM.
2. `RESUME_PARSER_MODE=rules` means resume parsing never calls LLM.
3. `hybrid` means call LLM first and fall back to rules on failure.
4. `OPENAI_BASE_URL` can be a compatible proxy, but should end at `/v1`.

## 3. Frontend Env

Put the following into `frontend/.env.local`:

```env
MATCH_BACKEND_URL=http://127.0.0.1:8000
NEXT_PUBLIC_MATCH_BACKEND_URL=http://127.0.0.1:8000
STUDENT_ACCOUNT_ID=00000000-0000-0000-0000-000000000000
NEXT_PUBLIC_STUDENT_ACCOUNT_ID=00000000-0000-0000-0000-000000000000
```

## 4. Start Commands

### Backend

```text
cd backend
python -m app.dev.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend

```text
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Expected frontend route:

```text
http://127.0.0.1:3000/match
```

## 5. Resume Text

Paste this into the resume input area:

```text
张晨，上海某高校计算机科学与技术专业本科，2026 届，正在寻找实习机会。

教育背景：
本科，计算机科学与技术，预计 2026 年毕业。

技能：
熟悉 Python、SQL、JavaScript、TypeScript、React、Next.js；
了解 FastAPI、MySQL、Git、数据分析、接口联调；
英语可用于阅读技术文档。

实习经历：
2025.06 - 2025.09 互联网公司 前端开发实习生
负责活动页面和后台管理页面开发，使用 React 完成组件开发与接口联调；
参与列表页、筛选模块、表单模块优化，提升页面可用性和加载体验；
与产品和后端协作，跟进需求上线与问题修复。

项目经历：
校园求职助手项目
基于 React 和 FastAPI 开发一个岗位推荐与简历管理系统；
负责前端页面开发、推荐结果展示、表单交互和接口联调；
项目中实现了岗位信息展示、筛选、匹配结果查看等功能。

补充说明：
主要求职方向为前端开发实习，也接受产品运营实习；希望参与互联网或 AI 相关产品，能尽快到岗，每周可实习 4-5 天，连续实习 3 个月以上。
```

## 6. Preference Text

Paste this into the preference input area:

```text
我希望寻找上海或杭州的前端开发实习、产品运营实习岗位，优先考虑互联网或 AI 相关公司，期望月薪 6k-10k。不考虑纯销售岗位，也不考虑长期出差岗位。
```

## 7. Manual Acceptance Path

Run the following in order:

1. Open `/match/profile/input`
2. Confirm the frontend student account is `00000000-0000-0000-0000-000000000000`
3. Paste the preference text from section 6
4. Save or continue to trigger preference parsing
5. Open `/match/profile/resume`
6. Paste the resume text from section 5
7. Submit resume parsing
8. Confirm parsed sections appear on the page
9. Confirm profile or continue to matching
10. Open `/match`
11. Confirm recommendation summary loads from the backend
12. Open `/match/recommendations`
13. Open one recommendation detail page

## 8. Preference Log Validation

Look for these logs:

1. `event=preference.parse_started`
2. `event=preference.parse_completed`
3. `event=preference.upserted`

Expected successful hybrid parse:

1. `parser_mode=hybrid`
2. `parser_status=ok`
3. `fallback_used=no`
4. `parsed_cities=[上海, 杭州]`
5. `parsed_job_types=[internship]`
6. `parsed_directions=[frontend, product_ops]`
7. `parsed_industries=[internet, ai]`
8. `parsed_exclusions=[sales, long_travel]`

If LLM failed and rules took over, you should see:

1. `event=preference.parse_fallback`
2. `parser_status=fallback`
3. `fallback_used=yes`

## 9. Resume Log Validation

Look for these logs:

1. `event=resume.parse_started`
2. `event=resume.parsed`
3. `event=resume.submission_parsed`

Expected successful hybrid parse:

1. `parser_mode=hybrid`
2. `parser_status=ok`
3. `fallback_used=no`
4. `parser_version=llm-v1`

Resume parsed content should roughly show:

1. `extracted_school=` with a school-like value or the value inside `education`
2. `skills=[Python, SQL, React ...]`
3. `internships_count >= 1`
4. `projects_count >= 1`

If LLM failed and rules took over, you should see:

1. `event=resume.parse_fallback`
2. `parser_status=fallback`
3. `fallback_used=yes`
4. `parser_version=rules-v1`

## 10. Match Result Validation

After both preference and resume parsing complete:

1. recommendation APIs should still complete
2. `/match` page should load without parser-related errors
3. recommendation list should either:
   - show real recommendations
   - or show zero-result diagnosis from the backend

Important:

Even if LLM fails, matching should still complete because both parser flows must fall back safely.

## 11. Quick Verdict Rules

### Both LLM paths succeeded

You see:

1. preference logs with `parser_status=ok` and `fallback_used=no`
2. resume logs with `parser_status=ok`, `fallback_used=no`, and `parser_version=llm-v1`

### Preference succeeded, resume fell back

You see:

1. preference `parser_status=ok`
2. resume `event=resume.parse_fallback`

### Resume succeeded, preference fell back

You see:

1. resume `parser_status=ok`
2. preference `event=preference.parse_fallback`

### Both fell back safely

You see:

1. both parser flows emit fallback logs
2. request still completes
3. no parser failure blocks matching

## 12. What To Send Back For Diagnosis

If you want a fast review of the manual run, send these log lines together:

1. `preference.parse_started`
2. `preference.parse_fallback` if present
3. `preference.parse_completed`
4. `preference.upserted`
5. `resume.parse_started`
6. `resume.parse_fallback` if present
7. `resume.parsed`
8. `resume.submission_parsed`
9. `match.start_completed`

With these lines, the parsing path and fallback path can be judged very quickly.
