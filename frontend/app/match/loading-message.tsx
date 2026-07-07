"use client";

import { useEffect, useState } from "react";

export function MatchLoadingMessage({
  messages,
  intervalMs = 3000
}: {
  messages: string[];
  intervalMs?: number;
}) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (messages.length <= 1) {
      return;
    }

    const timer = window.setInterval(() => {
      setIndex((current) => (current + 1) % messages.length);
    }, intervalMs);

    return () => {
      window.clearInterval(timer);
    };
  }, [intervalMs, messages]);

  return <p className="match-loading-subtext">{messages[index] ?? ""}</p>;
}