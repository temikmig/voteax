import type { components } from "@/shared/api/schema";

type Snapshot = components["schemas"]["ResultsBody"];

const states = { draft: 0, open: 1, closed: 2 };

export function publicResultsCredentials(environment: string | undefined) {
  // Protected Vercel previews need the same-origin Deployment Protection cookie.
  return environment === "preview" ? "same-origin" : "omit";
}

export function advancesSnapshot(
  previous: Snapshot | undefined,
  next: Snapshot,
) {
  if (!previous) return true;
  if (
    states[next.state] < states[previous.state] ||
    next.total < previous.total
  )
    return false;
  const counts = new Map(
    next.options.map((option) => [option.id, option.count]),
  );
  return previous.options.every(
    (option) => (counts.get(option.id) ?? -1) >= option.count,
  );
}

export function refreshDelay(failures: number, random = Math.random()) {
  const spread = failures ? 500 : 250;
  const target = failures ? 2000 * 2 ** Math.min(failures, 3) : 2000;
  return Math.min(15_000 - (spread - 1), target) + Math.floor(random * spread);
}
