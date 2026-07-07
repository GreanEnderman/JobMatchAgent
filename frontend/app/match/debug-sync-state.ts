import type { JobSyncResponse, JobSyncRunResponse } from "./api";

export type JobSyncDebugState = {
  status: "idle" | "queued" | "running" | "success" | "error";
  message: string | null;
  summary: JobSyncResponse["summary"] | null;
  triggeredAt: string | null;
  durationSeconds: number | null;
  logLines: string[];
  runId: string | null;
};

export function debugStateFromRun(run: JobSyncRunResponse): JobSyncDebugState {
  return {
    status:
      run.status === "succeeded"
        ? "success"
        : run.status === "failed"
          ? "error"
          : run.status,
    message: run.detail,
    summary: run.summary ?? null,
    triggeredAt: run.created_at,
    durationSeconds: run.duration_seconds,
    logLines: run.log_lines,
    runId: run.run_id
  };
}

export const initialJobSyncDebugState: JobSyncDebugState = {
  status: "idle",
  message: null,
  summary: null,
  triggeredAt: null,
  durationSeconds: null,
  logLines: [],
  runId: null
};
