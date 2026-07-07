# MATCH Preference LLM Parser Implementation Spec

## 0. Execution Board

Real-time implementation checklist for this document.

### P0 Current Status

- [x] Add parser config fields in `backend/app/core/config.py`
- [x] Add `ParsedPreferenceLLMResult` schema in `backend/app/llm/schemas.py`
- [x] Add normalization layer in `backend/app/students/preference_normalizer.py`
- [x] Add parser orchestration entry in `backend/app/students/preference_parser.py`
- [x] Replace `/match` preference parsing entry in `backend/app/match/router.py`
- [x] Persist parser metadata in `constraints`
- [x] Add parser lifecycle logs: `preference.parse_started`, `preference.parse_fallback`, `preference.parse_completed`
- [x] Add rule-mode and fallback-mode parser tests
- [x] Add real OpenAI Responses API HTTP client implementation
- [x] Add low-confidence fallback handling
- [x] Add LLM client contract tests
- [x] Run backend parser-related regression tests successfully

### P1 Remaining Work

- [x] Expand acceptance tests to cover every Sample A-E in one dedicated suite
- [x] Improve runbook and `.env.example` for real LLM local verification
- [x] Add more readable backend log summaries for successful LLM parses vs fallback parses
- [ ] Validate one real local call path with configured `OPENAI_API_KEY`

### P2 Optional Follow-ups

- [ ] Add partial-fill metrics for `hybrid` mode
- [ ] Add parser result inspection endpoint or dev-only debug surface
- [ ] Surface parser diagnosis in frontend debug UI

### Latest Verified Step

- `2026-06-18`: real LLM client, fallback chain, and parser regression suite passed locally.
- `2026-06-18`: acceptance sample suite, runbook updates, and readable parser log summaries passed locally.

## 1. Purpose

This document turns the earlier LLM parsing idea into an implementation-ready spec for the `/match` backend.

Primary goal:
- Replace the current weak natural-language preference extraction with a structured parser that can understand freer user input.

Non-goals for this phase:
- Do not replace recommendation scoring with LLM logic.
- Do not replace job filtering with LLM logic.
- Do not redesign `/match` frontend pages.
- Do not remove the existing rule parser fallback.

Scope of this phase:
- Parse `preference_text` into structured backend fields.
- Keep the current recommendation pipeline intact.
- Add observability, fallback, and tests so the feature is safe to ship.

## 2. Problem Statement

Current backend behavior:
- `preference_text` is partially parsed with brittle keyword rules.
- Chinese natural-language input often fails to populate:
  - `target_cities`
  - `target_job_types`
  - normalized `target_directions`
- When parsing fails, the entire sentence may be stored as one `target_direction`, which is not useful for downstream filtering or diagnostics.

Resulting issues:
1. User preference understanding is too weak.
2. Logs cannot clearly show what the system actually extracted.
3. Recommendation quality is artificially limited even when users provide good input.

## 3. Implementation Goal

After this work:

1. The backend can parse free-form preference text with an LLM.
2. The parser returns normalized structured fields.
3. The parser supports `rules`, `llm`, and `hybrid` modes.
4. `hybrid` mode is production-default for this feature.
5. Any LLM failure falls back safely to rules.
6. Logs clearly show:
   - raw input
   - parsed result
   - whether fallback happened
   - confidence and normalization outcome

## 4. Runtime Modes

Add one parser mode switch:

- `rules`
  - Only use current rule-based parsing.
  - No LLM call.

- `llm`
  - Only use LLM parsing.
  - If LLM fails, request still succeeds by downgrading to rules and logging a warning.
  - This mode exists for debugging and evaluation, not as the safest default.

- `hybrid`
  - Call LLM first.
  - Normalize and validate result.
  - Use rules to fill missing fields.
  - If LLM fails entirely, use rules only.
  - This is the recommended default mode.

Recommended defaults:
- Local development: `rules`
- Shared dev / staging / manual acceptance: `hybrid`

## 5. Files To Add Or Change

### New files

- `backend/app/llm/client.py`
- `backend/app/llm/schemas.py`
- `backend/app/students/preference_parser.py`
- `backend/app/students/preference_normalizer.py`
- `backend/tests/test_preference_parser_llm.py`
- `backend/tests/test_preference_parser_fallback.py`

### Existing files to change

- `backend/app/core/config.py`
- `backend/app/match/router.py`
- `backend/app/students/preferences.py`
- `backend/tests/test_match_logging.py`

## 6. Configuration Contract

Add the following settings in `backend/app/core/config.py`:

- `OPENAI_API_KEY: str | None`
- `OPENAI_MODEL: str`
- `PREFERENCE_PARSER_MODE: str`
- `PREFERENCE_PARSER_TIMEOUT_SECONDS: int`
- `PREFERENCE_PARSER_MAX_INPUT_CHARS: int`

Recommended values:

```env
OPENAI_API_KEY=
OPENAI_MODEL=gpt-5.4-mini
PREFERENCE_PARSER_MODE=hybrid
PREFERENCE_PARSER_TIMEOUT_SECONDS=10
PREFERENCE_PARSER_MAX_INPUT_CHARS=2000
```

Validation rules:
- `PREFERENCE_PARSER_MODE` must be one of `rules`, `llm`, `hybrid`
- If mode is `llm` or `hybrid`, missing `OPENAI_API_KEY` must not crash startup
- Missing `OPENAI_API_KEY` should trigger runtime fallback to rules and log `parser_status=fallback`

## 7. Data Model For Parsed Result

Create a Pydantic model in `backend/app/llm/schemas.py`:

```python
from pydantic import BaseModel, Field


class ParsedPreferenceLLMResult(BaseModel):
    target_cities: list[str] = Field(default_factory=list)
    target_job_types: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    salary_expectation: str | None = None
    accept_remote: bool | None = None
    exclusions: list[str] = Field(default_factory=list)
    confidence: float | None = None
    raw_summary: str | None = None
```

Create a second internal normalized model in `backend/app/students/preference_normalizer.py`:

```python
class ParsedPreferenceNormalized(BaseModel):
    target_cities: list[str]
    target_job_types: list[str]
    target_directions: list[str]
    target_industries: list[str]
    salary_expectation: str | None
    accept_remote: bool | None
    exclusions: list[str]
    confidence: float | None
```

Why split them:
- `ParsedPreferenceLLMResult` mirrors model output.
- `ParsedPreferenceNormalized` is guaranteed to conform to backend canonical values.

## 8. Canonical Output Dictionaries

This section must be implemented exactly. Do not improvise new canonical values during coding.

### 8.1 Job type canonical values

Allowed values:
- `internship`
- `fulltime`
- `campus_fulltime`
- `part_time`
- `other`

Normalization map:

| Raw phrase | Canonical |
| --- | --- |
| `实习` | `internship` |
| `日常实习` | `internship` |
| `暑期实习` | `internship` |
| `intern` | `internship` |
| `internship` | `internship` |
| `全职` | `fulltime` |
| `正式` | `fulltime` |
| `fulltime` | `fulltime` |
| `full-time` | `fulltime` |
| `校招全职` | `campus_fulltime` |
| `校招` | `campus_fulltime` |
| `应届全职` | `campus_fulltime` |
| `兼职` | `part_time` |
| `part-time` | `part_time` |

### 8.2 Direction canonical values

Allowed values:
- `frontend`
- `backend`
- `fullstack`
- `ios`
- `android`
- `qa`
- `devops`
- `data_analyst`
- `data_engineer`
- `ml_engineer`
- `algorithm`
- `product_manager`
- `product_ops`
- `operations`
- `growth_ops`
- `ui_ux`
- `business_analyst`
- `other`

Normalization map:

| Raw phrase | Canonical |
| --- | --- |
| `前端` | `frontend` |
| `前端开发` | `frontend` |
| `frontend` | `frontend` |
| `web 前端` | `frontend` |
| `后端` | `backend` |
| `后端开发` | `backend` |
| `backend` | `backend` |
| `全栈` | `fullstack` |
| `fullstack` | `fullstack` |
| `测试` | `qa` |
| `qa` | `qa` |
| `数据分析` | `data_analyst` |
| `data analyst` | `data_analyst` |
| `算法` | `algorithm` |
| `算法工程师` | `algorithm` |
| `机器学习` | `ml_engineer` |
| `产品经理` | `product_manager` |
| `产品` | `product_manager` |
| `产品运营` | `product_ops` |
| `运营` | `operations` |
| `增长运营` | `growth_ops` |
| `商业分析` | `business_analyst` |
| `business analyst` | `business_analyst` |

Rule:
- If both `产品运营` and plain `运营` appear, keep only `product_ops`.
- If no known direction is confidently extractable, use `other` only in `llm` mode result, but drop `other` before writing if there are any concrete directions.

### 8.3 Industry canonical values

Allowed values:
- `internet`
- `ai`
- `fintech`
- `ecommerce`
- `education`
- `gaming`
- `enterprise_software`
- `manufacturing`
- `healthcare`
- `other`

Normalization map:

| Raw phrase | Canonical |
| --- | --- |
| `互联网` | `internet` |
| `internet` | `internet` |
| `AI` | `ai` |
| `人工智能` | `ai` |
| `大模型` | `ai` |
| `金融科技` | `fintech` |
| `电商` | `ecommerce` |
| `教育` | `education` |
| `游戏` | `gaming` |
| `企业服务` | `enterprise_software` |
| `to b` | `enterprise_software` |
| `医疗` | `healthcare` |

### 8.4 Exclusion canonical values

Allowed values:
- `sales`
- `long_travel`
- `night_shift`
- `outsourcing`
- `small_company`
- `996`
- `pure_support`
- `other`

Normalization map:

| Raw phrase | Canonical |
| --- | --- |
| `销售` | `sales` |
| `纯销售` | `sales` |
| `长期出差` | `long_travel` |
| `高频出差` | `long_travel` |
| `夜班` | `night_shift` |
| `外包` | `outsourcing` |
| `小公司` | `small_company` |
| `996` | `996` |
| `纯客服` | `pure_support` |
| `纯支持` | `pure_support` |

### 8.5 City handling

Do not over-normalize cities in this phase.

Write the extracted city values in user-facing Chinese form when available:
- `上海`
- `杭州`
- `北京`
- `深圳`
- `广州`
- `香港`

Allowed aliases:
- `Shanghai` -> `上海`
- `Hangzhou` -> `杭州`
- `Beijing` -> `北京`
- `Shenzhen` -> `深圳`
- `Guangzhou` -> `广州`
- `Hong Kong` -> `香港`

## 9. LLM Prompt Contract

### 9.1 System prompt

Use this exact intent, wording may be adjusted slightly during coding but scope must stay the same:

```text
You are a job preference extraction engine.
Extract only information that is explicitly present in the user's text.
Do not guess missing values.
Return strict JSON only.

Target fields:
- target_cities
- target_job_types
- target_directions
- target_industries
- salary_expectation
- accept_remote
- exclusions
- confidence
- raw_summary

Rules:
- Preserve Chinese city names when present.
- Normalize job types to one of: internship, fulltime, campus_fulltime, part_time, other.
- Normalize directions to concise product/engineering domain labels.
- Put unwanted job characteristics into exclusions.
- If a field is not stated, return an empty list or null.
- confidence must be a float between 0 and 1.
- raw_summary must be a short one-sentence summary of what the user wants.
```

### 9.2 User message payload

Only send:
- the raw `preference_text`
- optional short instruction that explicit frontend fields should be treated as higher priority if separately provided

Recommended payload:

```json
{
  "preference_text": "..."
}
```

### 9.3 Structured output

Use OpenAI structured outputs / JSON schema mode. Do not parse free-form assistant text.

Implementation requirement:
- The client must request structured JSON matching `ParsedPreferenceLLMResult`
- If structured output is unsupported by chosen client wrapper, reject that implementation path and use the official supported structured-output flow instead

## 10. LLM Client Behavior

Implement `backend/app/llm/client.py` with one method:

```python
def extract_preference(preference_text: str) -> ParsedPreferenceLLMResult:
    ...
```

Requirements:
- enforce timeout
- trim input to `PREFERENCE_PARSER_MAX_INPUT_CHARS`
- raise typed exception on:
  - timeout
  - auth error
  - transport error
  - invalid structured payload

Typed exceptions to define:
- `LLMParseTimeoutError`
- `LLMParseTransportError`
- `LLMParseInvalidOutputError`

## 11. Parser Orchestration Contract

Create `backend/app/students/preference_parser.py` with:

```python
def parse_preference_text(
    *,
    preference_text: str,
    explicit_target_cities: list[str] | None = None,
    explicit_target_job_types: list[str] | None = None,
    explicit_target_directions: list[str] | None = None,
    explicit_target_industries: list[str] | None = None,
) -> ParsedPreferenceNormalized:
    ...
```

This function is the only parser entrypoint the rest of the app should call.

### 11.1 `rules` mode

- Run current rule parser only
- Normalize output
- Return normalized result

### 11.2 `llm` mode

- Run LLM parser
- Normalize output
- If LLM fails, log warning and run rules parser
- Return rules result with `fallback_used=yes`

### 11.3 `hybrid` mode

- Run LLM parser first
- Normalize LLM result
- Run rules parser second
- Merge fields with this precedence:
  - explicit frontend fields
  - normalized LLM fields
  - normalized rules fields

Merge policy:
- list fields:
  - use explicit list if non-empty
  - else use LLM list if non-empty
  - else use rules list
- scalar fields:
  - use explicit value if present
  - else use LLM value if present
  - else use rules value

## 12. Fallback Rules

Fallback behavior must be deterministic.

### 12.1 Full fallback to rules

Trigger full fallback when:
- API key missing in `llm` or `hybrid`
- timeout
- transport failure
- invalid JSON/schema
- model returns confidence below `0.30`

### 12.2 Partial fallback

Trigger partial fallback when:
- LLM succeeded but any of these fields are empty:
  - `target_cities`
  - `target_job_types`
  - `target_directions`
- In `hybrid` mode, fill missing fields from rules

### 12.3 Invalid value handling

If LLM returns out-of-dictionary values:
- drop invalid `target_job_types`
- map best-known aliases for directions and industries
- drop unknown exclusions unless explicitly preserved as `other`
- never write raw unnormalized direction phrases directly into `target_job_types`

## 13. Integration Point In Current Code

Replace the parsing logic inside:
- `backend/app/match/router.py`
- function `_build_preference_update_request(...)`

Target behavior:

```python
parsed = parse_preference_text(
    preference_text=payload.preference_text,
    explicit_target_cities=payload.target_cities,
    explicit_target_job_types=payload.target_job_types,
    explicit_target_directions=payload.target_directions,
    explicit_target_industries=payload.target_industries,
)
```

Then build `StudentPreferenceUpdateRequest` with:
- parsed fields
- original `preference_text` preserved in `constraints["preference_text"]`
- parsed exclusions preserved in `constraints["exclusions"]`
- parser metadata preserved in constraints:
  - `parser_mode`
  - `parser_status`
  - `fallback_used`
  - `llm_confidence`

## 14. Logging Contract

Add or extend logs so each run exposes parser behavior clearly.

### Required fields

- `event`
- `stage`
- `status`
- `summary`
- `student_account_id`
- `parser_mode`
- `parser_status`
- `fallback_used`
- `parsed_cities`
- `parsed_job_types`
- `parsed_directions`
- `parsed_industries`
- `parsed_exclusions`
- `llm_confidence`

### New events

- `preference.parse_started`
- `preference.parse_completed`
- `preference.parse_fallback`

### Example success log

```text
MATCH_FLOW | event=preference.parse_completed | stage=preference_parse | status=ok | summary=Preference parsed with LLM and normalized successfully | parser_mode=hybrid | parser_status=ok | fallback_used=no | parsed_cities=[上海, 杭州] | parsed_job_types=[internship] | parsed_directions=[frontend, product_ops] | parsed_industries=[internet, ai] | parsed_exclusions=[sales, long_travel] | llm_confidence=0.92
```

### Example fallback log

```text
MATCH_FLOW | event=preference.parse_fallback | stage=preference_parse | status=warning | summary=LLM parse failed, fell back to rules parser | parser_mode=hybrid | parser_status=fallback | fallback_used=yes | parsed_cities=[上海, 杭州] | parsed_job_types=[internship] | parsed_directions=[frontend] | llm_confidence=
```

## 15. Testing Plan

### 15.1 Unit tests for normalization

Create tests for:
- city alias normalization
- job type normalization
- direction normalization
- exclusion normalization

### 15.2 LLM contract tests

Mock the LLM client and assert:
- valid structured output is accepted
- invalid schema triggers fallback
- low confidence triggers fallback

### 15.3 Hybrid merge tests

Examples:

1. LLM gives city + direction, rules gives job type
   - final output includes all three

2. Frontend explicit `target_cities=["深圳"]`
   - final output must use `深圳` even if text says `上海`

3. LLM returns `target_directions=["前端开发"]`
   - final output must be `["frontend"]`

### 15.4 Logging tests

Extend `backend/tests/test_match_logging.py` or add dedicated parser log tests:
- assert `preference.parse_completed` emitted
- assert `parser_mode=...`
- assert `parsed_cities=...`
- assert fallback log appears when mock client fails

## 16. Acceptance Sample Set

These samples are mandatory.

### Sample A

Input:

```text
我希望寻找上海或杭州的前端开发实习、产品运营实习岗位，优先考虑互联网或 AI 相关公司，期望月薪 6k-10k。不考虑纯销售岗位，也不考虑长期出差岗位。
```

Expected:
- `target_cities=["上海", "杭州"]`
- `target_job_types=["internship"]`
- `target_directions=["frontend", "product_ops"]`
- `target_industries=["internet", "ai"]`
- `salary_expectation="6k-10k"`
- `exclusions=["sales", "long_travel"]`

### Sample B

Input:

```text
想找北京的后端全职岗位，接受 remote，优先企业服务或者金融科技。
```

Expected:
- `target_cities=["北京"]`
- `target_job_types=["fulltime"]`
- `target_directions=["backend"]`
- `target_industries=["enterprise_software", "fintech"]`
- `accept_remote=True`

### Sample C

Input:

```text
我想做数据分析或者商业分析，城市不限，不考虑外包。
```

Expected:
- `target_cities=[]`
- `target_job_types=[]`
- `target_directions=["data_analyst", "business_analyst"]`
- `exclusions=["outsourcing"]`

### Sample D

Input:

```text
希望有转正机会的暑期实习，地点深圳。
```

Expected:
- `target_cities=["深圳"]`
- `target_job_types=["internship"]`

### Sample E

Input:

```text
先看看有什么合适的机会。
```

Expected:
- parser returns mostly empty fields
- no invented city or direction
- rules fallback may still return empty

## 17. Implementation Sequence

1. Add config fields
2. Add LLM schemas
3. Add normalization dictionaries
4. Add rule parser wrapper output model
5. Add LLM client
6. Add parser orchestration
7. Replace `_build_preference_update_request(...)`
8. Add parser-specific logs
9. Add unit and fallback tests
10. Run backend test subset

## 17.1 Current Actual Progress Mapping

This section tracks what has already been implemented versus what remains.

Completed:
1. Add config fields
2. Add LLM schemas
3. Add normalization dictionaries
4. Add rule parser wrapper output model
5. Add LLM client
6. Add parser orchestration
7. Replace `_build_preference_update_request(...)`
8. Add parser-specific logs
9. Add unit and fallback tests
10. Run backend test subset

In progress:
1. Validate one real local call path with configured `OPENAI_API_KEY`

Not started:
1. Real-key local end-to-end validation

## 18. Done Criteria

This feature is implementation-complete only when all conditions below are true:

1. `hybrid` mode works end-to-end
2. No parser failure can block matching request completion
3. Sample A through E are covered by tests
4. Logs show parsed structured fields and fallback status
5. Existing recommendation flow still works when parser mode is `rules`
6. Backend tests for parser, fallback, and logging pass

## 19. Open Decisions Already Resolved

To avoid re-deciding during implementation:

- LLM is used only for preference parsing in this phase
- recommendation scoring remains rule-based
- fallback is mandatory
- `hybrid` is the preferred runtime mode
- city output preserves Chinese display values
- normalization dictionaries in this document are the source of truth for phase 1
