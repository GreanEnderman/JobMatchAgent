"use client";

import { useEffect, useRef } from "react";
import { useRouter } from "next/navigation";

import { startMatchingRunAction } from "./actions";

const START_PAYLOAD_KEY = "match:start-payload";

type StartPayload = {
  background_text: string;
  preference_text: string;
};

function readStartPayload(): StartPayload | null {
  const raw = sessionStorage.getItem(START_PAYLOAD_KEY);
  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw) as Partial<StartPayload>;
    return {
      background_text: String(parsed.background_text ?? ""),
      preference_text: String(parsed.preference_text ?? "")
    };
  } catch {
    return null;
  }
}

export function MatchLoadingRunner({
  nextHref = "/match/recommendations"
}: {
  nextHref?: string;
}) {
  const router = useRouter();
  const startedRef = useRef(false);

  useEffect(() => {
    if (startedRef.current) {
      return;
    }

    startedRef.current = true;
    const payload = readStartPayload();

    if (!payload) {
      router.replace("/match/recommendations/loading?state=error");
      return;
    }

    const formData = new FormData();
    formData.set("background_text", payload.background_text);
    formData.set("preference_text", payload.preference_text);

    void startMatchingRunAction(formData)
      .then((run) => {
        sessionStorage.removeItem(START_PAYLOAD_KEY);
        router.replace(run.next_href ?? nextHref);
      })
      .catch(() => {
        sessionStorage.removeItem(START_PAYLOAD_KEY);
        router.replace("/match/recommendations/loading?state=error");
      });
  }, [nextHref, router]);

  return null;
}
