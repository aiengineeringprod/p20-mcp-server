import { describe, expect, it } from "vitest";
import { glossary, tools } from "./knowledge-data";

describe("Knowledge Base content", () => {
  it("has a glossary entry and a tool entry for each item", () => {
    expect(glossary.length).toBeGreaterThanOrEqual(12);
    expect(new Set(glossary.map(([term]) => term)).size).toBe(glossary.length);
    expect(tools.every(([name, description, tag]) => name && description && tag)).toBe(true);
  });
});
