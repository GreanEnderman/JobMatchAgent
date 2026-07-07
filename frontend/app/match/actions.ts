"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  confirmStudentProfile,
  getStudentAccountId,
  recalculateRecommendations,
  startMatchFromInput,
  saveStudentPreference,
  sendRecommendationFeedback,
  submitResumeText,
  syncConfiguredJobs,
  updateMatchResumeDraft,
  type MatchRecommendationRunResponse
} from "./api";
import type { JobSyncDebugState } from "./debug-sync-state";
import { getMatchLoadingHref } from "./runtime";


function buildSyncLogLines(
  status: "success" | "error",
  durationSeconds: number,
  summary: JobSyncDebugState["summary"],
  detail: string | null = null
): string[] {
  const lines = [`Sync request finished in ${durationSeconds}s.`];
  if (summary) {
    lines.push(`Configured sources: ${summary.sources}.`);
    lines.push(`Fetched jobs: ${summary.fetched}.`);
    lines.push(`Created: ${summary.created}, updated: ${summary.updated}, skipped: ${summary.skipped}.`);
  }
  lines.push(
    status === "success"
      ? "The backend completed the sync request and refreshed local job records."
      : `The backend returned an error${detail ? `: ${detail}` : "."}`
  );
  return lines;
}
function requireStudentAccountId(): string {
  const studentAccountId = getStudentAccountId();
  if (!studentAccountId) {
    throw new Error("student_account_id_missing");
  }
  return studentAccountId;
}

function splitLines(value: FormDataEntryValue | null): string[] {
  return String(value ?? "")
    .split(/\r?\n|,/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function getTrimmedString(value: FormDataEntryValue | null): string {
  return String(value ?? "").trim();
}

function getOptionalString(value: FormDataEntryValue | null): string | null {
  const trimmed = getTrimmedString(value);
  return trimmed || null;
}

function getConfirmedFields(entries: Array<[key: string, present: boolean]>): string[] {
  return entries.filter(([, present]) => present).map(([key]) => key);
}

export async function savePreferenceAction(formData: FormData): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  await saveStudentPreference(studentAccountId, {
    target_cities: splitLines(formData.get("target_cities")),
    target_industries: splitLines(formData.get("target_industries")),
    target_job_types: splitLines(formData.get("target_job_types")),
    target_directions: splitLines(formData.get("target_directions")),
    salary_expectation: String(formData.get("salary_expectation") ?? "").trim() || null,
    accept_remote:
      String(formData.get("accept_remote") ?? "").trim() === ""
        ? null
        : String(formData.get("accept_remote")) === "true",
    constraints: {
      note: String(formData.get("note") ?? "").trim()
    }
  });
  revalidatePath("/match");
  revalidatePath("/match/profile/input");
  revalidatePath("/match/recommendations");
  redirect("/match/profile/input?saved=1");
}

export async function submitResumeTextAction(formData: FormData): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  const rawText = getTrimmedString(formData.get("raw_text"));
  if (!rawText) {
    redirect("/match/profile/resume?state=invalid");
  }
  await submitResumeText(studentAccountId, rawText);
  revalidatePath("/match");
  revalidatePath("/match/profile/resume");
  redirect("/match/profile/resume?state=saved");
}

export async function confirmProfileAction(formData: FormData): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  const resumeSubmissionId = getTrimmedString(formData.get("resume_submission_id"));
  const confirmedPayload = {
    school_name: getTrimmedString(formData.get("school_name")),
    major: getTrimmedString(formData.get("major")),
    grade: getTrimmedString(formData.get("grade")),
    skills: splitLines(formData.get("skills")),
    target_directions: splitLines(formData.get("target_directions")),
    projects: splitLines(formData.get("projects")).map((title) => ({ title })),
    internships: splitLines(formData.get("internships")).map((title) => ({ title }))
  };
  await confirmStudentProfile(studentAccountId, resumeSubmissionId, confirmedPayload);
  revalidatePath("/match");
  revalidatePath("/match/profile/input");
  revalidatePath("/match/profile/resume");
  revalidatePath("/match/recommendations");
  redirect("/match?confirmed=1");
}

export async function startMatchingAction(formData: FormData): Promise<void> {
  const run = await startMatchingRunAction(formData);
  redirect(getMatchLoadingHref(run.next_href ?? "/match/recommendations"));
}

export async function startMatchingRunAction(
  formData: FormData
): Promise<MatchRecommendationRunResponse> {
  const studentAccountId = requireStudentAccountId();
  const backgroundText = getTrimmedString(formData.get("background_text"));
  const preferenceText = getTrimmedString(formData.get("preference_text"));

  if (!backgroundText && !preferenceText) {
    redirect("/match/profile/input?state=invalid");
  }

  const run = await startMatchFromInput(studentAccountId, {
    background_text: backgroundText,
    preference_text: preferenceText
  });
  revalidatePath("/match");
  revalidatePath("/match/profile/input");
  revalidatePath("/match/profile/resume");
  revalidatePath("/match/recommendations");
  return run;
}

export async function saveResumeProfileAction(formData: FormData): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  const schoolName = getOptionalString(formData.get("school_name"));
  const major = getOptionalString(formData.get("major"));
  const grade = getOptionalString(formData.get("grade"));
  const graduationDate = getOptionalString(formData.get("graduation_date"));
  const internships = splitLines(formData.get("internships")).map((title) => ({ title }));
  const projects = splitLines(formData.get("projects")).map((title) => ({ title }));
  const skills = splitLines(formData.get("skills"));
  const certificates = splitLines(formData.get("certificates"));
  const languages = splitLines(formData.get("languages"));
  const targetDirections = splitLines(formData.get("target_directions"));

  const updated = await updateMatchResumeDraft(studentAccountId, {
    basics: {
      school_name: schoolName,
      major,
      grade,
      graduation_date: graduationDate
    },
    internships,
    projects,
    skills,
    certificates,
    languages,
    target_directions: targetDirections,
    confirmed_fields: getConfirmedFields([
      ["school_name", Boolean(schoolName)],
      ["major", Boolean(major)],
      ["grade", Boolean(grade)],
      ["graduation_date", Boolean(graduationDate)],
      ["internships", internships.length > 0],
      ["projects", projects.length > 0],
      ["skills", skills.length > 0],
      ["certificates", certificates.length > 0],
      ["languages", languages.length > 0],
      ["target_directions", targetDirections.length > 0]
    ])
  });

  revalidatePath("/match");
  revalidatePath("/match/profile/input");
  revalidatePath("/match/profile/resume");
  revalidatePath("/match/recommendations");

  if (!updated.validation.is_valid) {
    redirect("/match/profile/resume?state=invalid");
  }

  redirect("/match/recommendations");
}

export async function recalculateRecommendationsAction(): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  await recalculateRecommendations(studentAccountId);
  revalidatePath("/match");
  revalidatePath("/match/recommendations");
  redirect("/match/recommendations?recalculated=1");
}

export async function recommendationFeedbackAction(formData: FormData): Promise<void> {
  const studentAccountId = requireStudentAccountId();
  const recommendationId = getTrimmedString(formData.get("recommendation_id"));
  const action = getTrimmedString(formData.get("action")) as
    | "saved"
    | "unsaved"
    | "ignored"
    | "mark_applied";
  const nextPath = String(formData.get("next_path") ?? "/match/recommendations");
  await sendRecommendationFeedback(studentAccountId, recommendationId, action);
  revalidatePath("/match");
  revalidatePath("/match/recommendations");
  revalidatePath(`/match/recommendations/${recommendationId}`);
  redirect(nextPath);
}

export async function syncJobsDebugAction(
  _previousState: JobSyncDebugState,
  _formData: FormData
): Promise<JobSyncDebugState> {
  const startedAt = Date.now();

  try {
    const response = await syncConfiguredJobs();
    const triggeredAt = new Date().toISOString();
    const durationSeconds = Math.max(1, Math.round((Date.now() - startedAt) / 1000));

    revalidatePath("/match");
    revalidatePath("/match/debug");
    revalidatePath("/match/profile/input");
    revalidatePath("/match/recommendations");

    if (!response.ok) {
      return {
        status: "error",
        message: response.detail ?? "Job sync failed.",
        summary: response.summary ?? null,
        triggeredAt,
        durationSeconds,
        runId: null,
        logLines: buildSyncLogLines("error", durationSeconds, response.summary ?? null, response.detail ?? null)
      };
    }

    return {
      status: "success",
      message: "Job sync finished successfully.",
      summary: response.summary ?? null,
      triggeredAt,
      durationSeconds,
      runId: null,
      logLines: buildSyncLogLines("success", durationSeconds, response.summary ?? null)
    };
  } catch (error) {
    const durationSeconds = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
    const detail = error instanceof Error ? error.message : "Unexpected sync error.";
    return {
      status: "error",
      message: detail,
      summary: null,
      triggeredAt: new Date().toISOString(),
      durationSeconds,
      runId: null,
      logLines: buildSyncLogLines("error", durationSeconds, null, detail)
    };
  }
}