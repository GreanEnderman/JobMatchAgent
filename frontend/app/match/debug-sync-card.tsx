"use client";

import { useEffect, useRef, useState } from "react";

import type { JobSyncRunResponse } from "./api";
import {
  debugStateFromRun,
  initialJobSyncDebugState,
  type JobSyncDebugState
} from "./debug-sync-state";

const fallbackPendingMessages = [
  "Submitting sync request to backend...",
  "Listing jobs from configured sources...",
  "Fetching detail payloads where the provider exposes them...",
  "Writing updated records into the local database...",
  "Finalizing summary and refreshing debug status..."
];

async function parseResponse(response: Response): Promise<JobSyncRunResponse> {
  const payload = (await response.json()) as JobSyncRunResponse & { detail?: string };
  if (!response.ok) {
    throw new Error(payload.detail || `request_failed_${response.status}`);
  }
  return payload;
}

function SummaryGrid({ state }: { state: JobSyncDebugState }) {
  if (!state.summary) {
    return null;
  }

  return (
    <dl className="match-debug-summary-grid">
      <div>
        <dt>Sources</dt>
        <dd>{state.summary.sources}</dd>
      </div>
      <div>
        <dt>Fetched</dt>
        <dd>{state.summary.fetched}</dd>
      </div>
      <div>
        <dt>Created</dt>
        <dd>{state.summary.created}</dd>
      </div>
      <div>
        <dt>Updated</dt>
        <dd>{state.summary.updated}</dd>
      </div>
      <div>
        <dt>Skipped</dt>
        <dd>{state.summary.skipped}</dd>
      </div>
      <div>
        <dt>Duration</dt>
        <dd>{state.durationSeconds === null ? "-" : `${state.durationSeconds}s`}</dd>
      </div>
    </dl>
  );
}

function LogPanel({ state }: { state: JobSyncDebugState }) {
  const lines =
    state.logLines.length > 0
      ? state.logLines
      : state.status === "running" || state.status === "queued"
        ? fallbackPendingMessages.map((line) => `[pending] ${line}`)
        : [];

  if (!lines.length) {
    return null;
  }

  return (
    <section className="match-debug-log-panel">
      <strong>Readable sync log</strong>
      <ol>
        {lines.map((line, index) => (
          <li key={`${index}-${line}`}>{line}</li>
        ))}
      </ol>
    </section>
  );
}

export function MatchDebugSyncCard() {
  const [state, setState] = useState<JobSyncDebugState>(initialJobSyncDebugState);
  const [pending, setPending] = useState(false);
  const pollTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (pollTimerRef.current !== null) {
        window.clearTimeout(pollTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!state.runId || (state.status !== "queued" && state.status !== "running")) {
      return;
    }

    let cancelled = false;

    async function poll() {
      try {
        const response = await fetch(`/api/debug/job-sync/${state.runId}`, {
          method: "GET",
          cache: "no-store"
        });
        const run = await parseResponse(response);
        if (cancelled) {
          return;
        }
        const nextState = debugStateFromRun(run);
        setState(nextState);
        if (nextState.status === "queued" || nextState.status === "running") {
          pollTimerRef.current = window.setTimeout(poll, 2000);
          return;
        }
        setPending(false);
      } catch (error) {
        if (cancelled) {
          return;
        }
        setState((current) => ({
          ...current,
          status: "error",
          message: error instanceof Error ? error.message : "poll_failed",
          logLines: [
            ...current.logLines,
            `Polling failed: ${error instanceof Error ? error.message : "poll_failed"}`
          ]
        }));
        setPending(false);
      }
    }

    poll();

    return () => {
      cancelled = true;
      if (pollTimerRef.current !== null) {
        window.clearTimeout(pollTimerRef.current);
      }
    };
  }, [state.runId, state.status]);

  async function handleStart() {
    setPending(true);
    setState({
      ...initialJobSyncDebugState,
      status: "queued",
      message: "Submitting sync request...",
      logLines: ["[pending] Preparing backend sync run..."]
    });

    try {
      const response = await fetch("/api/debug/job-sync/start", {
        method: "POST",
        cache: "no-store"
      });
      const run = await parseResponse(response);
      setState(debugStateFromRun(run));
    } catch (error) {
      setState({
        ...initialJobSyncDebugState,
        status: "error",
        message: error instanceof Error ? error.message : "start_failed",
        logLines: [`Start failed: ${error instanceof Error ? error.message : "start_failed"}`]
      });
      setPending(false);
    }
  }

  const isRunning = pending || state.status === "queued" || state.status === "running";

  return (
    <section className="match-card match-debug-card">
      <div className="match-debug-head">
        <div>
          <span className="match-input-eyebrow">Debug Tools</span>
          <h2>Job source sync</h2>
          <p>Start a background sync run, then watch status and readable logs update without keeping one long request open.</p>
        </div>
      </div>

      <div className="match-debug-form">
        <button type="button" className="match-button match-button-primary" disabled={isRunning} onClick={handleStart}>
          {isRunning ? "Sync running..." : "Trigger full sync"}
        </button>
      </div>

      {state.message ? (
        <div className={`match-status-banner ${state.status === "error" ? "is-danger" : state.status === "success" ? "is-success" : ""}`}>
          <div>
            <strong>
              {state.status === "error"
                ? "Sync failed"
                : state.status === "success"
                  ? "Sync completed"
                  : "Sync in progress"}
            </strong>
            <p>{state.message}</p>
          </div>
        </div>
      ) : null}

      <SummaryGrid state={state} />
      <LogPanel state={state} />
    </section>
  );
}