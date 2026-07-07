import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const runtimeFile = readFileSync(new URL("../app/match/runtime.ts", import.meta.url), "utf8");
const actionsFile = readFileSync(new URL("../app/match/actions.ts", import.meta.url), "utf8");
const apiFile = readFileSync(new URL("../app/match/api.ts", import.meta.url), "utf8");
const inputFormFile = readFileSync(new URL("../app/match/input-form.tsx", import.meta.url), "utf8");
const loadingRunnerFile = readFileSync(new URL("../app/match/loading-runner.tsx", import.meta.url), "utf8");
const indexPage = readFileSync(new URL("../app/match/page.tsx", import.meta.url), "utf8");
const inputPage = readFileSync(new URL("../app/match/profile/input/page.tsx", import.meta.url), "utf8");
const resumePage = readFileSync(new URL("../app/match/profile/resume/page.tsx", import.meta.url), "utf8");
const recommendationsPage = readFileSync(
  new URL("../app/match/recommendations/page.tsx", import.meta.url),
  "utf8"
);
const detailPage = readFileSync(
  new URL("../app/match/recommendations/[recommendationId]/page.tsx", import.meta.url),
  "utf8"
);
const debugPage = readFileSync(new URL("../app/match/debug/page.tsx", import.meta.url), "utf8");
const debugCard = readFileSync(new URL("../app/match/debug-sync-card.tsx", import.meta.url), "utf8");
const loadingPage = readFileSync(
  new URL("../app/match/recommendations/loading/page.tsx", import.meta.url),
  "utf8"
);

assert.match(runtimeFile, /NEXT_PUBLIC_MATCH_FLOW_MODE === "real"/);
assert.match(runtimeFile, /export const isMockMatchFlow = matchFlowMode === "mock"/);
assert.match(runtimeFile, /export function getMatchLoadingHref/);

assert.match(actionsFile, /startMatchingAction/);
assert.match(actionsFile, /startMatchingRunAction/);
assert.match(actionsFile, /syncJobsDebugAction/);
assert.match(actionsFile, /syncConfiguredJobs/);
assert.match(actionsFile, /redirect\(getMatchLoadingHref\(run\.next_href \?\? "\/match\/recommendations"\)\)/);

assert.match(apiFile, /export async function syncConfiguredJobs/);
assert.match(apiFile, /export async function startJobSyncRun/);
assert.match(apiFile, /export async function fetchJobSyncRun/);
assert.match(apiFile, /"\/dev\/sync-jobs"/);
assert.match(apiFile, /"\/dev\/sync-jobs\/start"/);
assert.match(apiFile, /`\/dev\/sync-jobs\/runs\/\$\{runId\}`/);

assert.match(inputFormFile, /sessionStorage\.setItem/);
assert.match(inputFormFile, /router\.push\(loadingHref\)/);

assert.match(loadingRunnerFile, /startMatchingRunAction/);
assert.match(loadingRunnerFile, /sessionStorage\.removeItem/);

assert.match(indexPage, /redirect\("\/match\/profile\/input"\)/);

assert.match(inputPage, /MatchInputPage/);
assert.match(inputPage, /resolveMode/);
assert.match(inputPage, /resolveState/);
assert.match(inputPage, /fetchMatchInputDraft/);
assert.match(inputPage, /matchFlowMode === "real"/);

assert.match(resumePage, /MatchResumePage/);
assert.match(resumePage, /fetchMatchResumeDraft/);
assert.match(resumePage, /matchFlowMode === "real"/);

assert.match(recommendationsPage, /MatchRecommendationsPage/);
assert.match(recommendationsPage, /savedJobId/);
assert.match(recommendationsPage, /fetchMatchRecommendations/);
assert.match(recommendationsPage, /matchFlowMode === "real"/);

assert.match(detailPage, /MatchDetailPage/);
assert.match(detailPage, /jobDetail/);
assert.match(detailPage, /fetchMatchRecommendationDetail/);
assert.match(detailPage, /matchFlowMode === "real"/);

assert.match(debugPage, /MatchDebugSyncCard/);
assert.match(debugPage, /getBackendBaseUrl/);
assert.match(debugCard, /handleStart/);
assert.match(debugCard, /debugStateFromRun/);
assert.match(debugCard, /fetch\("\/api\/debug\/job-sync\/start"/);
assert.match(debugCard, /fetch\(`\/api\/debug\/job-sync\/\$\{state\.runId\}`/);
assert.match(debugCard, /Readable sync log/);

assert.match(loadingPage, /MatchLoadingPage/);
assert.match(loadingPage, /autoStart/);