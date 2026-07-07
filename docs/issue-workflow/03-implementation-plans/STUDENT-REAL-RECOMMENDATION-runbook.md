# STUDENT-REAL-RECOMMENDATION Runbook

## 1. Purpose

This runbook is the minimum local handoff for the formal `/match` flow:

1. backend runs from root `backend/`
2. frontend runs from `frontend/`
3. formal frontend route is `/match`
4. recommendation data comes from the rebuilt root backend, not `v1.0/backend`

## 2. Required environment

### Backend

Create `backend/.env` from `backend/.env.example`:

```env
APP_ENV=local
DATABASE_URL=sqlite:///./jobmatch.db
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-5.4-mini
PREFERENCE_PARSER_MODE=hybrid
RESUME_PARSER_MODE=hybrid
PREFERENCE_PARSER_TIMEOUT_SECONDS=10
PREFERENCE_PARSER_MAX_INPUT_CHARS=2000
RESUME_PARSER_MAX_INPUT_CHARS=4000
```

Notes:

1. `PREFERENCE_PARSER_MODE=rules` means never call LLM.
2. `PREFERENCE_PARSER_MODE=hybrid` means call LLM first and fall back to rules when needed.
3. Leave `OPENAI_API_KEY` empty if you only want rules-mode local verification.
4. Set `OPENAI_API_KEY` and keep `PREFERENCE_PARSER_MODE=hybrid` if you want real parser acceptance.
5. `OPENAI_BASE_URL` can point to the official API or a compatible proxy endpoint, but it should end at the `/v1` level.
6. `RESUME_PARSER_MODE=rules` keeps the old resume rules parser only.
7. `RESUME_PARSER_MODE=hybrid` lets resume parsing call LLM first and fall back to rules.

### Frontend

Create `frontend/.env.local` from `frontend/.env.example`:

```env
MATCH_BACKEND_URL=http://127.0.0.1:8000
NEXT_PUBLIC_MATCH_BACKEND_URL=http://127.0.0.1:8000
STUDENT_ACCOUNT_ID=<dev-student-account-id>
NEXT_PUBLIC_STUDENT_ACCOUNT_ID=<dev-student-account-id>
```

Use the `DEV_STUDENT_ACCOUNT_ID` value printed by `python -m app.dev.seed`.

For stable local verification, the default seeded student is:

```text
00000000-0000-0000-0000-000000000000
```

Notes:

1. `MATCH_BACKEND_URL` is the server-side fetch base for Next server components/actions.
2. `NEXT_PUBLIC_MATCH_BACKEND_URL` is kept aligned for browser-visible follow-up needs.
3. `STUDENT_ACCOUNT_ID` and `NEXT_PUBLIC_STUDENT_ACCOUNT_ID` should point to the same dev student.

## 3. Start commands

### Backend

```text
cd backend
python -m app.dev.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

`python -m app.dev.seed` will:

1. create local tables when missing
2. seed one dev student account
3. seed ATS jobs including China-location jobs
4. print `DEV_STUDENT_ACCOUNT_ID=<uuid>` for frontend env setup

Expected checks:

1. `GET http://127.0.0.1:8000/health` returns `{"status":"ok","service":"jobmatch-backend"}`
2. `GET http://127.0.0.1:8000/config/status` returns `app_env=local`
3. `GET http://127.0.0.1:8000/dev/seed-status` returns the seeded dev student snapshot

Recommended self-check:

1. Confirm `seed.student_account_id` is `00000000-0000-0000-0000-000000000000`
2. Confirm `seed.has_preference` is `true`
3. Confirm `seed.has_profile` is `true`
4. Confirm `seed.china_ats_job_count >= 1`

### Frontend

```text
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Expected route:

```text
http://127.0.0.1:3000/match
```

## 4. Verification commands

### Backend

```text
cd backend
python -m pytest
```

### Frontend

```text
cd frontend
npm test
npm run typecheck
npm run lint
```

## 5. Manual acceptance path

Run the following in order:

1. Open `/match/profile/input`
2. Confirm the seeded student account is the one in frontend env
3. Save target cities, target directions, job types, and salary expectation
4. Open `/match/profile/resume`
5. Paste resume text and submit parsing
6. Confirm parsed profile fields and trigger profile confirmation
7. Open `/match`
8. Confirm profile summary and recommendation summary are real backend data
9. Open `/match/recommendations`
10. Confirm recommendation list loads from the root backend
11. Confirm first-stage jobs are prioritized from ATS jobs with China locations
12. Open a recommendation detail page
13. Use `save`, `mark_applied`, and `ignore`
14. Refresh and confirm feedback state persists

## 6. Known first-release limits

1. No formal auth yet; dev student account is still environment-driven.
2. Resume parsing is text-first; file parsing is not the first-release path.
3. China job priority is rule-based over ATS jobs already in the dataset.
4. No China-local provider expansion is included in this issue.
5. Recommendation recalculation is still synchronous.
