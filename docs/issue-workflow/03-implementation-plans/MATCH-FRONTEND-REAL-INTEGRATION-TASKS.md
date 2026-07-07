# MATCH Frontend Real Integration Tasks

## 1. Document Purpose

This task sheet converts the current `/match` frontend-backend integration gaps into an executable file-level checklist.

Scope constraints:
- Do not redesign `/match` UI.
- Do not rewrite frontend information architecture.
- Only add the minimum behavior bindings required for real backend integration.
- Backend should adapt to the existing `/match` frontend contract where possible.
- Frontend changes should stay in the behavior layer: form wiring, action wiring, routing, and state transition fixes.

## 2. Current Status Summary

Current repo state is split into two layers:

1. Real data read paths already exist for part of `/match`
   - `frontend/app/match/profile/input/page.tsx`
   - `frontend/app/match/profile/resume/page.tsx`
   - `frontend/app/match/recommendations/page.tsx`
   - `frontend/app/match/recommendations/[recommendationId]/page.tsx`

2. Many user actions still behave like prototype-only interactions
   - Mock-only href helpers are still used in `real` mode
   - Multiple buttons are `type="button"` without submit or action handlers
   - Existing server actions in `frontend/app/match/actions.ts` are mostly not connected to UI controls

Result:
- The frontend can read real backend payloads in several pages
- The frontend still cannot complete the full real `/match` workflow

## 3. Goal

Reach a minimally usable real `/match` flow:

1. User can enter background and preference text on `/match/profile/input`
2. User can start matching in `real` mode
3. User can save or confirm resume-related data on `/match/profile/resume`
4. User can reach `/match/recommendations`
5. Recommendations list and detail show real backend data
6. At least one real feedback loop is writable from the frontend:
   - save job
   - unsave job
   - mark applied

## 4. Priority Plan

### P0: Required to unblock end-to-end flow

#### Task P0-1: Wire input page form submission

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
- Problem:
  - Input textareas are display-only controls with `defaultValue`
  - They do not sit inside a real form
  - They do not have stable `name` bindings for submit payloads
- Required work:
  - Wrap the input page editable region in a real `<form>`
  - Add stable field names for:
    - `background_text`
    - `preference_text`
  - Keep mock mode behavior intact unless it conflicts with real mode
- Done when:
  - Input page can submit actual user-entered values instead of static draft display

#### Task P0-2: Add real start-matching action

- Status: `todo`
- Files:
  - `frontend/app/match/actions.ts`
  - `frontend/app/match/api.ts`
  - `frontend/app/match/ui.tsx`
- Problem:
  - `开始匹配职位` has no real-mode submission path
  - `getStartMatchingHref()` is mock-only
- Required work:
  - Add a server action for real input-page submission
  - The action should call backend start-matching entrypoint
  - Submit both background and preference text
  - Redirect to either:
    - `/match/recommendations/loading`
    - or `/match/recommendations`
- Done when:
  - Clicking `开始匹配职位` in `real` mode triggers backend processing and page transition

#### Task P0-3: Fix input-page button disabled logic

- Status: `todo`
- Files:
  - `frontend/app/match/profile/input/page.tsx`
  - `frontend/app/match/ui.tsx`
- Problem:
  - Button state can fall into disabled rendering even when real mode is enabled
  - Current disabled logic is tightly coupled to prototype state mapping
- Required work:
  - Re-check how `draft.validation.is_valid` maps to UI state
  - Ensure backend-seeded or user-filled data can unlock the primary CTA
  - Do not rely on mock-only href existence as a condition for clickability
- Done when:
  - Real-mode users can reach a clickable start button whenever backend validation allows it

#### Task P0-4: Wire resume page save flow

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
  - `frontend/app/match/actions.ts`
  - `frontend/app/match/api.ts`
- Problem:
  - Resume page currently renders mostly as static prototype UI
  - Save action is not bound to real backend write behavior
- Required work:
  - Choose the minimum viable real flow:
    - text resume submission, or
    - confirmed profile submission
  - Bind the resume page primary action to that real flow
  - Preserve current page layout
- Done when:
  - Resume page can write real data to backend and move the user forward

#### Task P0-5: Make resume primary CTA real

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
- Problem:
  - `保存并开始匹配` is currently a static button
- Required work:
  - Convert the CTA into a real submit path
  - Ensure invalid state still blocks submission
  - Ensure valid state writes data and transitions correctly
- Done when:
  - Resume page primary CTA performs real behavior instead of prototype-only rendering

### P1: Required for a usable recommendations workflow

#### Task P1-1: Wire recommendation save from list page

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
  - `frontend/app/match/actions.ts`
- Problem:
  - Bookmark/save on recommendation cards still depends on mock-only navigation helpers
- Required work:
  - Bind the card save action to real recommendation feedback
  - Support at minimum:
    - `saved`
    - `unsaved`
- Done when:
  - Saving a job from the list page writes real backend feedback

#### Task P1-2: Wire recommendation save from detail page

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
- Problem:
  - Detail page secondary CTA is a static button
- Required work:
  - Bind detail page save action to the same feedback flow used by list page
  - Keep UI state aligned with backend response
- Done when:
  - Detail page save action is not prototype-only

#### Task P1-3: Wire mark-applied behavior

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
  - `frontend/app/match/actions.ts`
- Problem:
  - Detail page primary CTA still uses prototype route behavior
- Required work:
  - Connect primary CTA to real `mark_applied` feedback
  - Preserve `expired` behavior as read-only if needed
- Done when:
  - At least one real apply-state transition is writable from detail page

### P2: Recommended to remove obvious prototype leftovers

#### Task P2-1: Fix input-page upload-resume entry in real mode

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
  - `frontend/app/match/runtime.ts`
- Problem:
  - Upload-resume entry currently relies on `getMockHref()`
- Required work:
  - Ensure real mode can navigate to `/match/profile/resume`
- Done when:
  - Upload-resume entry is clickable in real mode

#### Task P2-2: Fix resume-return navigation

- Status: `todo`
- Files:
  - `frontend/app/match/runtime.ts`
  - `frontend/app/match/ui.tsx`
- Problem:
  - Resume return helper is still mock-only
- Required work:
  - Provide a real-mode return target for input-flow continuation
- Done when:
  - Resume flow can return to input flow without mock-only routing

#### Task P2-3: Wire continue-search action

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
- Problem:
  - `继续寻找` is a static button
- Required work:
  - Route the user back to supplement input flow
- Done when:
  - The button performs a real navigation path

#### Task P2-4: Fix adjust-info and reset modal navigation

- Status: `todo`
- Files:
  - `frontend/app/match/ui.tsx`
  - `frontend/app/match/runtime.ts`
- Problem:
  - Modal close/cancel/confirm actions still depend on mock-only helper functions
- Required work:
  - Ensure real mode has stable navigation for:
    - close
    - cancel
    - confirm reset
- Done when:
  - Modals are fully usable in real mode

## 5. File-Level Task Table

| File | Required changes | Priority |
| --- | --- | --- |
| `frontend/app/match/ui.tsx` | Add real forms, field names, action bindings, real CTA wiring, save/apply wiring, real navigation fallbacks | P0/P1/P2 |
| `frontend/app/match/actions.ts` | Add input start-matching action, reuse or extend feedback actions, ensure redirect paths fit real flow | P0/P1 |
| `frontend/app/match/api.ts` | Add missing request wrapper(s) for start-matching or feedback if not already present | P0/P1 |
| `frontend/app/match/runtime.ts` | Reduce mock-only routing dependence for real mode navigation helpers | P0/P2 |
| `frontend/app/match/profile/input/page.tsx` | Revisit state mapping from backend validation to UI CTA state | P0 |
| `frontend/app/match/profile/resume/page.tsx` | Ensure fetched draft shape still fits new submit path | P0 |
| `frontend/app/match/recommendations/page.tsx` | Keep read path stable while UI actions become real | P1 |
| `frontend/app/match/recommendations/[recommendationId]/page.tsx` | Keep detail read path stable while UI actions become real | P1 |

## 6. Existing Building Blocks to Reuse

Reuse these before adding anything new:

- Existing server actions:
  - `savePreferenceAction`
  - `submitResumeTextAction`
  - `confirmProfileAction`
  - `recalculateRecommendationsAction`
- Existing real data fetch pages:
  - input page
  - resume page
  - recommendation list page
  - recommendation detail page
- Existing backend endpoints already aligned to `/match`:
  - `/match/profile/input`
  - `/match/profile/input/start-matching`
  - `/match/profile/resume`
  - `/match/recommendations`
  - `/match/recommendations/{recommendationId}`

## 7. Recommended Execution Order

1. `ui.tsx` + `actions.ts` for input-page form and start-matching
2. `ui.tsx` + `actions.ts` for resume-page submit path
3. `ui.tsx` + `actions.ts` for recommendation save/apply feedback
4. `runtime.ts` cleanup for real navigation helpers
5. Regression verification across `/match/profile/input` -> `/match/recommendations`

## 8. Verification Checklist

After implementation, all items below should pass:

- [ ] `/match/profile/input` loads real draft data
- [ ] User can type and submit input-page values in `real` mode
- [ ] `开始匹配职位` is clickable in `real` mode when validation is satisfied
- [ ] Submit transitions to loading or recommendation page
- [ ] `/match/recommendations` renders real backend recommendations
- [ ] `/match/recommendations/[recommendationId]` renders real detail data
- [ ] Resume page can write real backend data
- [ ] Recommendation save action writes feedback
- [ ] Recommendation applied action writes feedback
- [ ] No primary `/match` action depends on `getMockHref()` in `real` mode

## 9. Non-Goals

These are explicitly out of scope for this task sheet:

- Redesigning `/match` UI
- Replacing the page structure
- Introducing a new frontend state-management framework
- Rebuilding recommendation presentation logic
- Adding authentication beyond current development account assumptions
- Expanding the current ATS provider scope
