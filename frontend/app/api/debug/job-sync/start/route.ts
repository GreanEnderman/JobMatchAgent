import { NextResponse } from "next/server";

import { getBackendBaseUrl } from "../../../../match/api";

export async function POST() {
  try {
    const response = await fetch(`${getBackendBaseUrl()}/dev/sync-jobs/start`, {
      method: "POST",
      cache: "no-store"
    });

    const payload = await response.json();
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        detail: error instanceof Error ? error.message : "proxy_start_failed"
      },
      { status: 500 }
    );
  }
}