export interface AttemptView {
  number: number;
  outcome: string;
  latency_ms: number;
  backoff_ms: number;
}

export const outcomeLabels: Record<string, string> = {
  succeeded: "Succeeded",
  dependency_timeout: "Dependency timeout",
  unknown_remote_outcome: "Unknown remote outcome",
  authorization: "Not authorised",
  validation: "Invalid arguments",
  not_found: "Not found",
  conflict: "Conflict",
  internal: "Internal failure",
};

export function outcomeLabel(code: string | null | undefined): string {
  if (!code) return "Unknown";
  return outcomeLabels[code] ?? code.replace(/_/g, " ");
}

/** Human lines for each attempt, so the retry story is readable without the JSON. */
export function attemptLines(attempts: AttemptView[]): string[] {
  return attempts.map((attempt) => {
    const wait = attempt.backoff_ms > 0 ? `, then back off ${Math.round(attempt.backoff_ms)} ms` : "";
    return `Attempt ${attempt.number}: ${attempt.outcome} after ${Math.round(attempt.latency_ms)} ms${wait}`;
  });
}

export function formatMilliseconds(value: number | null | undefined): string {
  if (value === null || value === undefined) return "n/a";
  return value < 1000 ? `${Math.round(value)} ms` : `${(value / 1000).toFixed(2)} s`;
}

export function auditOutcomeTone(outcome: string): "good" | "warn" | "bad" {
  if (outcome === "succeeded" || outcome === "replayed") return "good";
  if (outcome === "denied" || outcome === "conflict" || outcome === "validation" || outcome === "not_found") return "warn";
  return "bad";
}
