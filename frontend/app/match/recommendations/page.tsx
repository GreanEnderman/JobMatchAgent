import { MatchRecommendationsPage } from "../ui";
import type {
  MatchAdjustChoice,
  MatchRecommendationsState,
  MatchResetChoice
} from "../data";
import {
  fetchMatchRecommendations,
  getStudentAccountId,
  type MatchRecommendationListResponse
} from "../api";
import { matchFlowMode } from "../runtime";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function pickString(value: string | string[] | undefined): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function resolveState(value: string | undefined): MatchRecommendationsState {
  return value === "empty" || value === "error" ? value : "default";
}

function resolveChoice(value: string | undefined): MatchAdjustChoice {
  return value === "resume" || value === "reset" ? value : "supplement";
}

function resolveResetChoice(value: string | undefined): MatchResetChoice {
  return value === "rewrite" ? value : "upload";
}

function buildRecommendationsProps(payload: MatchRecommendationListResponse) {
  return {
    state: (payload.overview.total === 0 ? "empty" : "default") as MatchRecommendationsState,
    heroTitle: `已为你找到 ${payload.overview.total} 个推荐岗位`,
    heroDescription:
      payload.status_description ??
      "系统已根据你的背景与偏好整理出当前优先推荐结果。",
    overviewChips: [
      {
        label: "推荐总数",
        value: String(payload.overview.total),
        tone: "dark" as const
      },
      {
        label: "高匹配岗位",
        value: String(payload.overview.high_match_count),
        tone: "blue" as const
      }
    ],
    jobs: payload.items.map((item) => ({
      id: item.recommendation_id,
      title: item.title,
      company: item.company_name,
      city: item.city ?? item.country ?? "-",
      salary: item.salary_text ?? "-",
      score: item.score,
      scoreTone: item.score_tone,
      actionLabel: item.action_label,
      actionTone: item.action_tone,
      logoText: item.logo_text,
      logoTone: item.logo_tone,
      reasonTone: item.reason_tone,
      reasonIcon: item.reason_icon,
      reasons: item.reasons,
      tags: item.tags,
      saved: item.saved
    }))
  };
}

export default async function MatchRecommendationsRoutePage({
  searchParams
}: {
  searchParams?: SearchParams;
}) {
  const params = searchParams ? await searchParams : {};
  const state = resolveState(pickString(params.state));
  const sheet = pickString(params.sheet);
  const dialog = pickString(params.dialog);
  const choice = resolveChoice(pickString(params.choice));
  const resetChoice = resolveResetChoice(pickString(params.resetChoice));
  const savedJobId = pickString(params.saved);

  if (matchFlowMode === "real") {
    const studentAccountId = getStudentAccountId();
    if (studentAccountId) {
      let payload: MatchRecommendationListResponse | null = null;
      try {
        payload = await fetchMatchRecommendations(studentAccountId);
      } catch {}

      if (payload) {
        const realProps = buildRecommendationsProps(payload);
        return (
          <MatchRecommendationsPage
            state={realProps.state}
            sheet={sheet}
            dialog={dialog}
            choice={choice}
            resetChoice={resetChoice}
            savedJobId={savedJobId}
            heroTitle={realProps.heroTitle}
            heroDescription={realProps.heroDescription}
            overviewChips={realProps.overviewChips}
            jobs={realProps.jobs}
          />
        );
      }

      return (
        <MatchRecommendationsPage
          state="error"
          sheet={sheet}
          dialog={dialog}
          choice={choice}
          resetChoice={resetChoice}
          savedJobId={savedJobId}
        />
      );
    }
  }

  return (
    <MatchRecommendationsPage
      state={state}
      sheet={sheet}
      dialog={dialog}
      choice={choice}
      resetChoice={resetChoice}
      savedJobId={savedJobId}
    />
  );
}
