"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export function MatchLoadingRedirect({
  nextHref,
  delayMs = 1400
}: {
  nextHref?: string;
  delayMs?: number;
}) {
  const router = useRouter();

  useEffect(() => {
    if (!nextHref) {
      return;
    }

    const timer = window.setTimeout(() => {
      router.replace(nextHref);
    }, delayMs);

    return () => {
      window.clearTimeout(timer);
    };
  }, [delayMs, nextHref, router]);

  return null;
}
