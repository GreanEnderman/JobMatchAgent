import { jobDetail } from "../../data";
import { MatchDetailPage } from "../../ui";
import type {
  MatchAdjustChoice,
  MatchDetail,
  MatchDetailState,
  MatchResetChoice
} from "../../data";
import {
  fetchMatchRecommendationDetail,
  getStudentAccountId
} from "../../api";
import { matchFlowMode } from "../../runtime";

type Params = Promise<{ recommendationId: string }>;
type SearchParams = Promise<Record<string, string | string[] | undefined>>;
type QueryParams = Record<string, string | string[] | undefined>;
type DetailResponse = Awaited<ReturnType<typeof fetchMatchRecommendationDetail>>;

const FACT_LABELS: Record<string, string> = {
  workplace: "Workplace",
  employment: "Employment type",
  team: "Team",
  department: "Department",
  locations: "Locations",
  source: "Source",
  openings: "Openings"
};

const VALUE_LABELS: Record<string, string> = {
  remote: "Remote",
  onsite: "On-site",
  hybrid: "Hybrid",
  internship: "Internship",
  fulltime: "Full-time",
  campus_fulltime: "Campus full-time",
  openings_unknown: "Openings not specified",
  high_match: "High match",
  strong_match: "Strong match",
  worth_trying: "Worth trying",
  cautious_match: "Cautious match",
  skill_alignment: "Skill overlap",
  career_fit: "Career fit",
  team_context: "Team context",
  job_match_summary: "Match summary"
};

const ACRONYMS = new Set([
  "AI",
  "API",
  "APIS",
  "BI",
  "CA",
  "DBT",
  "ETL",
  "GTM",
  "LLM",
  "ML",
  "NLP",
  "NY",
  "QA",
  "RAG",
  "SQL",
  "UI",
  "UX",
  "WA"
]);

function pickString(value: string | string[] | undefined): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function resolveState(value: string | undefined): MatchDetailState {
  return value === "saved" || value === "applied" || value === "expired" ? value : "default";
}

function resolveChoice(value: string | undefined): MatchAdjustChoice {
  return value === "resume" || value === "reset" ? value : "supplement";
}

function resolveResetChoice(value: string | undefined): MatchResetChoice {
  return value === "rewrite" ? value : "upload";
}

function mapDetailState(value: string, expired: boolean): MatchDetailState {
  if (expired) {
    return "expired";
  }
  return value === "saved" || value === "applied" ? value : "default";
}

function decodeEntities(value: string): string {
  return value
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">");
}

function stripHtml(value: string): string {
  return decodeEntities(
    value
      .replace(/<li[^>]*>/gi, "\n- ")
      .replace(/<(\/)?(p|div|section|article|ul|ol|br|h1|h2|h3|h4|h5|h6)>/gi, "\n")
      .replace(/<[^>]+>/g, " ")
  )
    .replace(/\r/g, "\n")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function humanizeToken(value: string): string {
  const cleaned = stripHtml(value).trim();
  if (!cleaned) {
    return "";
  }

  const mapped = VALUE_LABELS[cleaned.toLowerCase()];
  if (mapped) {
    return mapped;
  }

  return cleaned
    .split(/[\s_-]+/)
    .filter(Boolean)
    .map((part) => {
      const upper = part.toUpperCase();
      if (ACRONYMS.has(upper)) {
        return upper === "APIS" ? "APIs" : upper;
      }
      return part.charAt(0).toUpperCase() + part.slice(1).toLowerCase();
    })
    .join(" ");
}

function formatPublishedText(value: string | null | undefined): string {
  const text = value?.trim();
  if (!text) {
    return "-";
  }
  const match = text.match(/^(\d+)_days_ago$/);
  if (!match) {
    return humanizeToken(text);
  }
  const days = Number(match[1]);
  if (days <= 0) {
    return "Posted today";
  }
  if (days === 1) {
    return "Posted 1 day ago";
  }
  return `Posted ${days} days ago`;
}

function formatOpeningsText(value: string | null | undefined): string {
  const text = value?.trim();
  if (!text) {
    return "-";
  }
  if (text === "openings_unknown") {
    return "Openings not specified";
  }
  return humanizeToken(text);
}

function formatSummary(value: string): string {
  const cleaned = stripHtml(value);
  return cleaned || "This role is aligned with your current profile and preferences.";
}

function normalizeLocation(value: string | null | undefined): string {
  const cleaned = stripHtml(value ?? "");
  return cleaned || "-";
}

function normalizeListItem(value: string): string {
  return stripHtml(value)
    .replace(/^-\s*/, "")
    .replace(/\s+([,.;:!?])/g, "$1")
    .trim();
}

function extractReadableBullets(...sources: Array<string | string[] | null | undefined>): string[] {
  const result: string[] = [];

  function push(item: string) {
    const cleaned = normalizeListItem(item);
    if (!cleaned) {
      return;
    }
    if (cleaned.length < 8 && !ACRONYMS.has(cleaned.toUpperCase())) {
      return;
    }
    if (!result.includes(cleaned)) {
      result.push(cleaned);
    }
  }

  for (const source of sources) {
    const values = Array.isArray(source) ? source : source ? [source] : [];
    for (const raw of values) {
      const htmlListMatches = [...raw.matchAll(/<li[^>]*>([\s\S]*?)<\/li>/gi)];
      if (htmlListMatches.length > 0) {
        for (const match of htmlListMatches) {
          push(match[1]);
        }
        continue;
      }

      const cleaned = stripHtml(raw);
      for (const line of cleaned.split(/\n+/)) {
        push(line);
      }
    }
  }

  return result;
}
function uniqueStrings(values: string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];

  for (const value of values) {
    const cleaned = value.trim();
    if (!cleaned || seen.has(cleaned)) {
      continue;
    }
    seen.add(cleaned);
    result.push(cleaned);
  }

  return result;
}

function formatFact(
  fact: DetailResponse["facts"][number]
): MatchDetail["facts"][number] | null {
  const label = FACT_LABELS[fact.label.toLowerCase()] ?? humanizeToken(fact.label);
  const value = humanizeToken(fact.value);
  if (!label || !value) {
    return null;
  }
  return { label, value };
}

function formatRecommendationCards(detail: DetailResponse): MatchDetail["recommendationCards"] {
  const fallbackTitles = ["Skill overlap", "Career fit", "Team context"];
  const fromCards = detail.recommendation_cards
    .map((card, index) => ({
      title: VALUE_LABELS[card.title.toLowerCase()] ?? fallbackTitles[index] ?? humanizeToken(card.title),
      text: normalizeListItem(card.text),
      icon: card.icon
    }))
    .filter((card) => card.text);

  if (fromCards.length > 0) {
    return fromCards;
  }

  return detail.reasons.slice(0, 3).map((reason, index) => ({
    title: fallbackTitles[index] ?? `Reason ${index + 1}`,
    text: normalizeListItem(reason),
    icon: index === 0 ? "brain" : index === 1 ? "trend" : "group"
  }));
}

function formatRequirementCards(detail: DetailResponse): MatchDetail["requirements"] {
  return detail.requirement_cards
    .map((item) => {
      const title = humanizeToken(item.title);
      let text = normalizeListItem(item.text);
      if (/^must_have_skill:/i.test(item.text)) {
        text = `The role explicitly lists ${title} as a required skill.`;
      } else if (item.text === "gap_to_close") {
        text = "This is a likely gap to evaluate before applying.";
      }
      return {
        title,
        text,
        icon: item.icon
      };
    })
    .filter((card) => card.title && card.text);
}

function formatRecruiter(detail: DetailResponse): MatchDetail["recruiter"] {
  const quote = detail.recruiter.quote.startsWith("hiring_for_")
    ? `Hiring for ${detail.title}.`
    : normalizeListItem(detail.recruiter.quote);

  return {
    ...detail.recruiter,
    role: humanizeToken(detail.recruiter.role),
    quote: quote || `Hiring for ${detail.title}.`
  };
}

function buildDetail(detail: DetailResponse): MatchDetail {
  const facts = detail.facts
    .map(formatFact)
    .filter((fact): fact is MatchDetail["facts"][number] => fact !== null);
  const workContent = uniqueStrings(
    extractReadableBullets(detail.work_content, detail.description).slice(0, 6)
  );
  const idealProfile = uniqueStrings(
    extractReadableBullets(detail.ideal_profile, detail.skills, detail.missing_requirements).slice(0, 6)
  );
  const benefits = uniqueStrings(detail.header.benefits.map(normalizeListItem).filter(Boolean));
  const skillTags = uniqueStrings(detail.skill_tags.map(humanizeToken).filter(Boolean));

  return {
    id: detail.recommendation_id,
    title: stripHtml(detail.header.title),
    company: stripHtml(detail.header.company_name),
    city: normalizeLocation(detail.header.city),
    district: normalizeLocation(detail.header.district),
    salary: detail.header.salary_text ?? "-",
    openings: formatOpeningsText(detail.header.openings_text),
    published: formatPublishedText(detail.header.published_text),
    benefits,
    score: detail.score,
    scoreLabel: humanizeToken(detail.score_label),
    summary: formatSummary(detail.summary),
    recruiter: formatRecruiter(detail),
    facts,
    recommendationCards: formatRecommendationCards(detail),
    requirements: formatRequirementCards(detail),
    workContent: workContent.length > 0 ? workContent : ["See the full description for more role details."],
    idealProfile,
    skillTags
  };
}

export default async function MatchDetailRoutePage({
  params,
  searchParams
}: {
  params: Params;
  searchParams?: SearchParams;
}) {
  const { recommendationId } = await params;
  const query: QueryParams = searchParams ? await searchParams : {};
  const state = resolveState(pickString(query.state));
  const sheet = pickString(query.sheet);
  const dialog = pickString(query.dialog);
  const choice = resolveChoice(pickString(query.choice));
  const resetChoice = resolveResetChoice(pickString(query.resetChoice));

  if (matchFlowMode === "real") {
    const studentAccountId = getStudentAccountId();
    if (studentAccountId) {
      let detail: Awaited<ReturnType<typeof fetchMatchRecommendationDetail>> | null = null;
      try {
        detail = await fetchMatchRecommendationDetail(studentAccountId, recommendationId);
      } catch {}

      if (detail) {
        return (
          <MatchDetailPage
            detail={buildDetail(detail)}
            state={mapDetailState(detail.state, detail.expired)}
            sheet={sheet}
            dialog={dialog}
            choice={choice}
            resetChoice={resetChoice}
          />
        );
      }
    }
  }

  const detail =
    recommendationId === jobDetail.id
      ? jobDetail
      : {
          ...jobDetail,
          id: recommendationId
        };

  return (
    <MatchDetailPage
      detail={detail}
      state={state}
      sheet={sheet}
      dialog={dialog}
      choice={choice}
      resetChoice={resetChoice}
    />
  );
}