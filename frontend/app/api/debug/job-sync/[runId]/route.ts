import { NextRequest, NextResponse } from "next/server";

import { getBackendBaseUrl } from "../../../../match/api";

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ runId: string }> }
) {
  const { runId } = await context.params;

  try {
    const response = await fetch(`${getBackendBaseUrl()}/dev/sync-jobs/runs/${runId}`, {
      method: "GET",
      cache: "no-store"
    });

    const payload = await response.json();
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        detail: error instanceof Error ? error.message : "proxy_status_failed"
      },
      { status: 500 }
    );
  }
}