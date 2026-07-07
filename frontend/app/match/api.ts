export type CompletionResponse = {
  score: number;
  completed_items: string[];
  missing_items: string[];
};

export type MatchValidationResponse = {
  is_valid: boolean;
  blocking_reasons: string[];
  suggested_next_state: string;
};

export type MatchInputDraftResponse = {
  student_account_id: string;
  state: string;
  mode: string;
  background_text: string;
  preference_text: string;
  validation: MatchValidationResponse;
  completed_items: string[];
  missing_items: string[];
  updated_at: string | null;
};

export type MatchResumeSectionItem = {
  title: string;
  detail: string | null;
};

export type MatchResumeDraftResponse = {
  student_account_id: string;
  state: string;
  basics: {
    school_name: string | null;
    major: string | null;
    grade: string | null;
    graduation_date: string | null;
  };
  skills: string[];
  internships: MatchResumeSectionItem[];
  projects: MatchResumeSectionItem[];
  certificates: string[];
  languages: string[];
  target_directions: string[];
  completion_score: number;
  validation: MatchValidationResponse;
  completed_items: string[];
  missing_items: string[];
  latest_resume_submission_id: string | null;
  updated_at: string | null;
};

export type MatchRecommendationTag = {
  label: string;
  tone: "dark" | "soft";
};

export type MatchRecommendationCardResponse = {
  recommendation_id: string;
  title: string;
  company_name: string;
  city: string | null;
  country: string | null;
  salary_text: string | null;
  score: number;
  level: string;
  score_tone: "dark" | "blue";
  action_label: string;
  action_tone: "dark" | "blue";
  logo_text: string;
  logo_tone: "dark" | "blue" | "teal";
  reason_tone: "gray" | "blue";
  reason_icon: "spark" | "bolt" | "rocket";
  tags: MatchRecommendationTag[];
  reasons: string[];
  risks: string[];
  suggested_action: string | null;
  saved: boolean;
  applied: boolean;
  source_url: string | null;
};

export type MatchRecommendationListResponse = {
  student_account_id: string;
  state: string;
  overview: {
    total: number;
    saved_count: number;
    applied_count: number;
    high_match_count: number;
  };
  status_title: string | null;
  status_description: string | null;
  items: MatchRecommendationCardResponse[];
};

export type MatchRecommendationDetailResponse = {
  student_account_id: string;
  recommendation_id: string;
  state: string;
  title: string;
  company_name: string;
  city: string | null;
  country: string | null;
  salary_text: string | null;
  score: number;
  level: string;
  action_label: string;
  header: {
    title: string;
    company_name: string;
    city: string | null;
    district: string | null;
    published_text: string | null;
    salary_text: string | null;
    openings_text: string | null;
    benefits: string[];
  };
  score_label: string;
  summary: string;
  recruiter: {
    name: string;
    role: string;
    quote: string;
    initials: string;
  };
  facts: Array<{ label: string; value: string }>;
  recommendation_cards: Array<{ title: string; text: string; icon: "brain" | "trend" | "group" }>;
  requirement_cards: Array<{ title: string; text: string; icon: "shield" | "code" | "globe" | "chart" }>;
  work_content: string[];
  ideal_profile: string[];
  description: string;
  requirements: string | null;
  skills: string[];
  skill_tags: string[];
  reasons: string[];
  missing_requirements: string[];
  risk_warnings: string[];
  expired: boolean;
  suggested_action: string | null;
  saved: boolean;
  applied: boolean;
  source_url: string | null;
};

export type MatchRecommendationRunResponse = {
  task_run_id: string;
  student_account_id: string;
  status: string;
  progress_stage: string;
  next_href: string | null;
  error_code: string | null;
};

export type StudentPreferenceResponse = {
  student_account_id: string;
  target_cities: string[];
  target_industries: string[];
  target_job_types: string[];
  target_directions: string[];
  company_preferences: Record<string, unknown>;
  salary_expectation: string | null;
  accept_remote: boolean | null;
  accept_relocation: boolean | null;
  accept_small_company: boolean | null;
  prefer_large_company: boolean | null;
  constraints: Record<string, unknown>;
  preference_tags: string[];
  completion: CompletionResponse;
  updated_at: string | null;
};

export type ResumeSubmissionResponse = {
  id: string;
  student_account_id: string;
  source_type: string;
  file_name: string | null;
  file_size: number | null;
  parse_status: string;
  parsed_payload: Record<string, unknown>;
  confirmed_payload: Record<string, unknown>;
  error_message: string | null;
  parser_version: string;
  created_at: string;
  updated_at: string;
};

export type StudentProfileResponse = {
  student_account_id: string;
  school_name: string | null;
  major: string | null;
  grade: string | null;
  graduation_date: string | null;
  availability: Record<string, unknown>;
  internships: Array<Record<string, unknown>>;
  projects: Array<Record<string, unknown>>;
  skills: string[];
  certificates: string[];
  languages: string[];
  target_directions: string[];
  confirmed_fields: string[];
  low_confidence_fields: string[];
  profile_version: number;
  completion: CompletionResponse;
  impact_summary: string[];
  updated_at: string | null;
};

export type RecommendationRecalculateResponse = {
  student_account_id: string;
  task_run_id: string;
  candidate_count: number;
  recommended_count: number;
  high_match_count: number;
  scoring_version: string;
  explanation_version: string;
};

export type JobSyncResponse = {
  ok: boolean;
  detail?: string;
  summary?: {
    sources: number;
    fetched: number;
    created: number;
    updated: number;
    skipped: number;
  };
};

export type JobSyncRunResponse = {
  run_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_seconds: number | null;
  detail: string | null;
  summary: JobSyncResponse["summary"] | null;
  log_lines: string[];
};

export type StudentRecommendationItem = {
  id: string;
  job_id: string;
  title: string;
  company_name: string;
  city: string | null;
  job_type: string;
  score: number;
  level: string;
  match_reasons: string[];
  missing_requirements: string[];
  risk_warnings: string[];
  suggested_action: string | null;
  deadline: string | null;
  posted_at: string | null;
  saved: boolean;
  ignored: boolean;
  applied: boolean;
};

export type StudentRecommendationListResponse = {
  items: StudentRecommendationItem[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
};

export type StudentRecommendationDetailResponse = {
  item: StudentRecommendationItem;
  description: string;
  requirements: string | null;
  skills: string[];
  source_url: string | null;
};

type FetchOptions = {
  method?: "GET" | "POST" | "PUT";
  body?: unknown;
  cache?: RequestCache;
};

export function getBackendBaseUrl(): string {
  return (
    process.env.MATCH_BACKEND_URL ||
    process.env.NEXT_PUBLIC_MATCH_BACKEND_URL ||
    "http://127.0.0.1:8000"
  );
}

export function getStudentAccountId(): string | null {
  return (
    process.env.STUDENT_ACCOUNT_ID ||
    process.env.NEXT_PUBLIC_STUDENT_ACCOUNT_ID ||
    null
  );
}

async function fetchJson<T>(path: string, options: FetchOptions = {}): Promise<T> {
  const response = await fetch(`${getBackendBaseUrl()}${path}`, {
    method: options.method ?? "GET",
    headers: {
      "Content-Type": "application/json"
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    cache: options.cache ?? "no-store"
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = (await response.json()) as { detail?: string };
      detail = payload.detail ?? detail;
    } catch {}
    throw new Error(detail || `request_failed_${response.status}`);
  }

  return (await response.json()) as T;
}

export async function fetchStudentPreference(
  studentAccountId: string
): Promise<StudentPreferenceResponse> {
  return fetchJson<StudentPreferenceResponse>(
    `/student/preferences?student_account_id=${studentAccountId}`
  );
}

export async function fetchMatchInputDraft(
  studentAccountId: string
): Promise<MatchInputDraftResponse> {
  return fetchJson<MatchInputDraftResponse>(
    `/match/profile/input?student_account_id=${studentAccountId}`
  );
}

export async function fetchMatchResumeDraft(
  studentAccountId: string
): Promise<MatchResumeDraftResponse> {
  return fetchJson<MatchResumeDraftResponse>(
    `/match/profile/resume?student_account_id=${studentAccountId}`
  );
}

export async function fetchMatchRecommendations(
  studentAccountId: string
): Promise<MatchRecommendationListResponse> {
  return fetchJson<MatchRecommendationListResponse>(
    `/match/recommendations?student_account_id=${studentAccountId}`
  );
}

export async function fetchMatchRecommendationDetail(
  studentAccountId: string,
  recommendationId: string
): Promise<MatchRecommendationDetailResponse> {
  return fetchJson<MatchRecommendationDetailResponse>(
    `/match/recommendations/${recommendationId}?student_account_id=${studentAccountId}`
  );
}

export async function recalculateMatchRecommendations(
  studentAccountId: string
): Promise<MatchRecommendationRunResponse> {
  return fetchJson<MatchRecommendationRunResponse>(
    `/match/recommendations/recalculate?student_account_id=${studentAccountId}`,
    {
      method: "POST"
    }
  );
}

export async function startMatchFromInput(
  studentAccountId: string,
  payload: {
    background_text: string;
    preference_text: string;
  }
): Promise<MatchRecommendationRunResponse> {
  return fetchJson<MatchRecommendationRunResponse>(
    `/match/profile/input/start-matching?student_account_id=${studentAccountId}`,
    {
      method: "POST",
      body: payload
    }
  );
}

export async function updateMatchResumeDraft(
  studentAccountId: string,
  payload: {
    basics: {
      school_name: string | null;
      major: string | null;
      grade: string | null;
      graduation_date: string | null;
    };
    internships: Array<{ title: string }>;
    projects: Array<{ title: string }>;
    skills: string[];
    certificates: string[];
    languages: string[];
    target_directions: string[];
    confirmed_fields: string[];
    recalculate?: boolean;
  }
): Promise<MatchResumeDraftResponse> {
  return fetchJson<MatchResumeDraftResponse>(
    `/match/profile/resume?student_account_id=${studentAccountId}`,
    {
      method: "PUT",
      body: {
        availability: {},
        recalculate: true,
        ...payload
      }
    }
  );
}

export async function saveStudentPreference(
  studentAccountId: string,
  payload: {
    target_cities: string[];
    target_industries: string[];
    target_job_types: string[];
    target_directions: string[];
    salary_expectation?: string | null;
    accept_remote?: boolean | null;
    constraints?: Record<string, unknown>;
  }
): Promise<StudentPreferenceResponse> {
  return fetchJson<StudentPreferenceResponse>(
    `/student/preferences?student_account_id=${studentAccountId}`,
    {
      method: "PUT",
      body: {
        company_preferences: {},
        accept_relocation: null,
        accept_small_company: null,
        prefer_large_company: null,
        ...payload
      }
    }
  );
}

export async function fetchStudentProfile(
  studentAccountId: string
): Promise<StudentProfileResponse | null> {
  return fetchJson<StudentProfileResponse | null>(
    `/student/profile?student_account_id=${studentAccountId}`
  );
}

export async function syncConfiguredJobs(): Promise<JobSyncResponse> {
  return fetchJson<JobSyncResponse>("/dev/sync-jobs", {
    method: "POST"
  });
}

export async function startJobSyncRun(): Promise<JobSyncRunResponse> {
  return fetchJson<JobSyncRunResponse>("/dev/sync-jobs/start", {
    method: "POST"
  });
}

export async function fetchJobSyncRun(runId: string): Promise<JobSyncRunResponse> {
  return fetchJson<JobSyncRunResponse>(`/dev/sync-jobs/runs/${runId}`);
}

export async function submitResumeText(
  studentAccountId: string,
  rawText: string
): Promise<ResumeSubmissionResponse> {
  return fetchJson<ResumeSubmissionResponse>("/student/resume-submissions/text", {
    method: "POST",
    body: {
      student_account_id: studentAccountId,
      raw_text: rawText
    }
  });
}

export async function fetchLatestResumeSubmission(
  studentAccountId: string
): Promise<ResumeSubmissionResponse | null> {
  return fetchJson<ResumeSubmissionResponse | null>(
    `/student/resume-submissions/latest?student_account_id=${studentAccountId}`
  );
}

export async function confirmStudentProfile(
  studentAccountId: string,
  resumeSubmissionId: string,
  confirmedPayload: Record<string, unknown>
): Promise<StudentProfileResponse> {
  return fetchJson<StudentProfileResponse>("/student/profile/confirm", {
    method: "POST",
    body: {
      student_account_id: studentAccountId,
      resume_submission_id: resumeSubmissionId,
      confirmed_payload: confirmedPayload
    }
  });
}

export async function recalculateRecommendations(
  studentAccountId: string
): Promise<RecommendationRecalculateResponse> {
  return fetchJson<RecommendationRecalculateResponse>(
    `/student/recommendations/recalculate?student_account_id=${studentAccountId}`,
    {
      method: "POST"
    }
  );
}

export async function fetchStudentRecommendations(
  studentAccountId: string,
  tab: "all" | "saved" | "applied" = "all"
): Promise<StudentRecommendationListResponse> {
  return fetchJson<StudentRecommendationListResponse>(
    `/student/recommendations?student_account_id=${studentAccountId}&tab=${tab}`
  );
}

export async function fetchStudentRecommendationDetail(
  studentAccountId: string,
  recommendationId: string
): Promise<StudentRecommendationDetailResponse> {
  return fetchJson<StudentRecommendationDetailResponse>(
    `/student/recommendations/${recommendationId}?student_account_id=${studentAccountId}`
  );
}

export async function sendRecommendationFeedback(
  studentAccountId: string,
  recommendationId: string,
  action: "saved" | "unsaved" | "ignored" | "mark_applied"
): Promise<void> {
  await fetchJson(`/student/recommendations/${recommendationId}/feedback`, {
    method: "POST",
    body: {
      student_account_id: studentAccountId,
      action
    }
  });
}
