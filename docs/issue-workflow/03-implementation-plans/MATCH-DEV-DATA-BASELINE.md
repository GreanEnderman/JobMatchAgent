# MATCH Dev Data Baseline

## 1. Purpose

This document fixes the local backend data baseline for formal `/match` frontend-backend integration.

It exists to avoid the most common local integration failure:

1. backend starts successfully
2. endpoints exist
3. but frontend still cannot render a stable `/match` flow because dev data is incomplete or inconsistent

## 2. Fixed local seed baseline

When root `backend/` runs with:

```env
APP_ENV=local
```

the app startup path executes `seed_dev_data()` automatically.

The local seed baseline is:

1. fixed dev student account id
   - `00000000-0000-0000-0000-000000000000`
2. fixed dev student email
   - `dev-student@jobmatch.local`
3. seeded student artifacts
   - `StudentPreference`
   - `StudentProfile`
   - `ResumeSubmission`
4. seeded ATS jobs
   - includes China-location ATS jobs
   - includes non-China ATS sample for candidate filtering verification

## 3. Seed verification endpoint

Backend provides a read-only local verification endpoint:

```text
GET /dev/seed-status
```

Expected response shape includes:

1. `app_env`
2. `seed.student_account_id`
3. `seed.has_preference`
4. `seed.has_profile`
5. `seed.has_resume_submission`
6. `seed.seed_job_count`
7. `seed.china_ats_job_count`
8. `seed.seed_job_titles`

## 4. Integration gating checks

Before wiring formal `/match` frontend pages to real backend APIs, verify:

1. `GET /health` succeeds
2. `GET /config/status` reports `app_env=local`
3. `GET /dev/seed-status` succeeds
4. `seed.student_account_id == 00000000-0000-0000-0000-000000000000`
5. `seed.has_preference == true`
6. `seed.has_profile == true`
7. `seed.has_resume_submission == true`
8. `seed.china_ats_job_count >= 1`

## 5. Frontend env alignment

For local integration, frontend should use:

```env
MATCH_BACKEND_URL=http://127.0.0.1:8000
NEXT_PUBLIC_MATCH_BACKEND_URL=http://127.0.0.1:8000
STUDENT_ACCOUNT_ID=00000000-0000-0000-0000-000000000000
NEXT_PUBLIC_STUDENT_ACCOUNT_ID=00000000-0000-0000-0000-000000000000
```

## 6. Why this matters

This baseline gives the project one stable local truth for:

1. input page reads
2. resume page reads
3. recommendation list rendering
4. recommendation detail rendering
5. recommendation feedback persistence checks

It reduces integration ambiguity and keeps the next step focused on the thin frontend wiring only.
