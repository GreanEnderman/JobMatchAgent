import { MatchLoadingPage } from "../../ui";
import type { MatchLoadingState } from "../../data";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function MatchLoadingRoutePage({
  searchParams
}: {
  searchParams?: SearchParams;
}) {
  const params = searchParams ? await searchParams : {};
  const state = typeof params.state === "string" ? params.state : undefined;
  const nextHref = typeof params.next === "string" ? params.next : undefined;
  const resolvedState: MatchLoadingState = state === "error" ? "error" : "loading";

  return <MatchLoadingPage state={resolvedState} nextHref={nextHref} autoStart={resolvedState === "loading"} />;
}
