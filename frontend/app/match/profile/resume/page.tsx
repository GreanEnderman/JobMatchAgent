import { MatchResumePage } from "../../ui";
import type { MatchResumeState } from "../../data";
import {
  fetchMatchResumeDraft,
  getStudentAccountId,
  type MatchResumeDraftResponse
} from "../../api";
import { matchFlowMode } from "../../runtime";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function resolveState(value: string | undefined): MatchResumeState {
  return value === "invalid" || value === "saved" ? value : "default";
}

function toMultiline(items: Array<string | null | undefined>): string {
  return items
    .map((item) => item?.trim())
    .filter(Boolean)
    .join("\n");
}

function buildResumeDraft(draft: MatchResumeDraftResponse) {
  return {
    schoolName: draft.basics.school_name ?? "",
    major: draft.basics.major ?? "",
    grade: draft.basics.grade ?? "",
    graduationDate: draft.basics.graduation_date ?? "",
    internships: toMultiline(draft.internships.map((item) => item.title || item.detail || "")),
    projects: toMultiline(draft.projects.map((item) => item.title || item.detail || "")),
    skills: draft.skills,
    certificates: draft.certificates.join(", "),
    targetDirections: draft.target_directions.join(", "),
    languages: draft.languages.join(", "),
    validationMessages:
      draft.validation.blocking_reasons.length > 0
        ? draft.validation.blocking_reasons
        : draft.missing_items
  };
}

export default async function MatchResumeRoutePage({
  searchParams
}: {
  searchParams?: SearchParams;
}) {
  const params = searchParams ? await searchParams : {};
  const state = typeof params.state === "string" ? params.state : undefined;

  if (matchFlowMode === "real") {
    const studentAccountId = getStudentAccountId();
    if (studentAccountId) {
      let draft: MatchResumeDraftResponse | null = null;
      try {
        draft = await fetchMatchResumeDraft(studentAccountId);
      } catch {}

      if (draft) {
        return (
          <MatchResumePage
            state={resolveState(draft.validation.is_valid ? draft.state : "invalid")}
            draft={buildResumeDraft(draft)}
          />
        );
      }
    }
  }

  return <MatchResumePage state={resolveState(state)} />;
}
