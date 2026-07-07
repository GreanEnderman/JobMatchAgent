import type { MatchDetailState, MatchResetChoice } from "./data";

export type MatchFlowMode = "mock" | "real";

export const matchFlowMode: MatchFlowMode =
  process.env.NEXT_PUBLIC_MATCH_FLOW_MODE === "real" ? "real" : "mock";

export const isMockMatchFlow = matchFlowMode === "mock";

export const MATCH_PROFILE_INPUT_ROUTE = "/match/profile/input";
export const MATCH_RESUME_ROUTE = "/match/profile/resume";
export const MATCH_RECOMMENDATIONS_ROUTE = "/match/recommendations";

export function getMockHref(href: string): string | undefined {
  return isMockMatchFlow ? href : undefined;
}

export function getMatchLoadingHref(nextHref: string): string {
  const params = new URLSearchParams({ next: nextHref });
  return `/match/recommendations/loading?${params.toString()}`;
}

export function getStartMatchingHref(): string | undefined {
  return getMockHref(getMatchLoadingHref(MATCH_RECOMMENDATIONS_ROUTE));
}

export function getResumeDraftReturnHref(): string | undefined {
  return `${MATCH_PROFILE_INPUT_ROUTE}?state=filled`;
}

export function getSavedRecommendationsHref(jobId: string): string | undefined {
  return getMockHref(`${MATCH_RECOMMENDATIONS_ROUTE}?saved=${jobId}`);
}

export function getContinueSearchHref(): string | undefined {
  return `${MATCH_PROFILE_INPUT_ROUTE}?mode=supplement&state=filled`;
}

export function getResetDialogHref(choice: MatchResetChoice): string | undefined {
  return getMockHref(`${MATCH_RECOMMENDATIONS_ROUTE}?dialog=reset-confirm&resetChoice=${choice}`);
}

export function getResetConfirmHref(choice: MatchResetChoice): string | undefined {
  const href =
    choice === "rewrite"
      ? `${MATCH_PROFILE_INPUT_ROUTE}?mode=reset&state=filled`
      : MATCH_RESUME_ROUTE;

  return href;
}

export function getDetailPrimaryHref(
  recommendationId: string,
  state: MatchDetailState,
  fallbackHref: string
): string | undefined {
  if (isMockMatchFlow) {
    if (state === "default") {
      return `/match/recommendations/${recommendationId}?state=applied`;
    }

    return MATCH_RECOMMENDATIONS_ROUTE;
  }

  return state === "default" ? undefined : fallbackHref;
}

export function getDetailSavedHref(recommendationId: string): string | undefined {
  return getMockHref(`/match/recommendations/${recommendationId}?state=saved`);
}
