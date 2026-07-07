import { MatchInputPage } from "../../ui";
import type { MatchHeroMode, MatchInputState } from "../../data";
import { fetchMatchInputDraft, getStudentAccountId } from "../../api";
import { matchFlowMode } from "../../runtime";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function pickString(value: string | string[] | undefined): string | undefined {
  return typeof value === "string" ? value : undefined;
}

function resolveMode(value: string | undefined): MatchHeroMode {
  return value === "supplement" || value === "reset" ? value : "default";
}

function resolveState(value: string | undefined): MatchInputState {
  return value === "filled" || value === "invalid" || value === "submitting" ? value : "default";
}

export default async function MatchInputRoutePage({
  searchParams
}: {
  searchParams?: SearchParams;
}) {
  const params = searchParams ? await searchParams : {};
  const mode = resolveMode(pickString(params.mode));
  const state = resolveState(pickString(params.state));

  if (matchFlowMode === "real") {
    const studentAccountId = getStudentAccountId();
    if (studentAccountId) {
      let draft: Awaited<ReturnType<typeof fetchMatchInputDraft>> | null = null;
      try {
        draft = await fetchMatchInputDraft(studentAccountId);
      } catch {}

      if (draft) {
        return (
          <MatchInputPage
            mode={mode}
            state={resolveState(draft.validation.is_valid ? draft.state : "invalid")}
            draft={draft.background_text}
            preferenceDraft={draft.preference_text}
          />
        );
      }
    }
  }

  return (
    <MatchInputPage
      mode={mode}
      state={state}
      draft={pickString(params.draft)}
      preferenceDraft={pickString(params.preferenceDraft)}
    />
  );
}
