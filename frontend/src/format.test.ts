import { describe, expect, it } from "vitest";
import { attemptLines, auditOutcomeTone, formatMilliseconds, outcomeLabel } from "./format";
import { withFreshKey } from "./Console";
import type { ToolSummary } from "./types";

describe("attemptLines", () => {
  it("describes each attempt and its backoff", () => {
    const lines = attemptLines([
      { number: 1, outcome: "timeout", latency_ms: 500.4, backoff_ms: 25 },
      { number: 2, outcome: "succeeded", latency_ms: 21.2, backoff_ms: 0 },
    ]);
    expect(lines).toEqual([
      "Attempt 1: timeout after 500 ms, then back off 25 ms",
      "Attempt 2: succeeded after 21 ms",
    ]);
  });

  it("returns nothing for an empty attempt list", () => {
    expect(attemptLines([])).toEqual([]);
  });
});

describe("outcomeLabel", () => {
  it("maps known codes and humanises unknown ones", () => {
    expect(outcomeLabel("unknown_remote_outcome")).toBe("Unknown remote outcome");
    expect(outcomeLabel("some_new_code")).toBe("some new code");
    expect(outcomeLabel(null)).toBe("Unknown");
  });
});

describe("formatMilliseconds", () => {
  it("shows milliseconds under a second and seconds above it", () => {
    expect(formatMilliseconds(420)).toBe("420 ms");
    expect(formatMilliseconds(1500)).toBe("1.50 s");
    expect(formatMilliseconds(null)).toBe("n/a");
  });
});

describe("auditOutcomeTone", () => {
  it("classifies outcomes into good, warning and bad tones", () => {
    expect(auditOutcomeTone("replayed")).toBe("good");
    expect(auditOutcomeTone("denied")).toBe("warn");
    expect(auditOutcomeTone("unknown_remote_outcome")).toBe("bad");
  });
});

describe("withFreshKey", () => {
  const sideEffect: ToolSummary = {
    name: "add_case_note", description: "", required_role: "operator", side_effect: true, idempotent: true,
    input_schema: { properties: { idempotency_key: { type: "string" } } },
  };
  const readOnly: ToolSummary = { ...sideEffect, name: "get_case", input_schema: { properties: { case_id: { type: "string" } } } };

  it("adds a fresh idempotency key only to tools that take one", () => {
    const keys = ["key-a", "key-b"];
    const next = () => keys.shift() as string;
    expect(withFreshKey(sideEffect, { case_id: "CASE-1001" }, next)).toEqual({ case_id: "CASE-1001", idempotency_key: "key-a" });
    expect(withFreshKey(readOnly, { case_id: "CASE-1001" }, next)).toEqual({ case_id: "CASE-1001" });
  });
});
