import { describe, expect, it, vi } from "vitest";
import { buildRequest, classify, parseArguments, postMcp, PROTOCOL_VERSION } from "./jsonrpc";
import type { JsonRpcResponse } from "./types";

describe("buildRequest", () => {
  it("builds a JSON-RPC 2.0 request with increasing ids", () => {
    const first = buildRequest("tools/list");
    const second = buildRequest("tools/list");
    expect(first).toEqual({ jsonrpc: "2.0", id: expect.any(Number), method: "tools/list" });
    expect(second.id).toBeGreaterThan(first.id);
  });

  it("omits params when none are given and includes them when given", () => {
    expect("params" in buildRequest("tools/list")).toBe(false);
    expect(buildRequest("tools/call", { name: "x" }, 7).params).toEqual({ name: "x" });
  });
});

describe("parseArguments", () => {
  it("accepts a JSON object", () => {
    expect(parseArguments('{"query":"payment"}')).toEqual({ ok: true, value: { query: "payment" } });
  });

  it("treats empty text as an empty object", () => {
    expect(parseArguments("")).toEqual({ ok: true, value: {} });
  });

  it("rejects invalid JSON, arrays, scalars and null", () => {
    for (const text of ["{bad", "[1,2]", "42", "null", '"text"']) {
      expect(parseArguments(text).ok).toBe(false);
    }
  });
});

describe("classify", () => {
  it("reads a success result", () => {
    const response: JsonRpcResponse = { jsonrpc: "2.0", id: 1, result: { isError: false, content: [] } };
    expect(classify(response).kind).toBe("success");
  });

  it("reads a tool error with its taxonomy code and retry flag", () => {
    const response: JsonRpcResponse = {
      jsonrpc: "2.0", id: 2,
      result: {
        isError: true,
        content: [{ type: "text", text: "{}" }],
        structuredContent: { error: { code: "dependency_timeout", message: "slow", retryable: true } },
      },
    };
    expect(classify(response)).toEqual({ kind: "tool_error", code: "dependency_timeout", message: "slow", retryable: true });
  });

  it("reads a protocol error separately from a tool error", () => {
    const response: JsonRpcResponse = { jsonrpc: "2.0", id: 3, error: { code: -32602, message: "Invalid params" } };
    expect(classify(response)).toMatchObject({ kind: "protocol_error", code: "-32602", retryable: null });
  });

  it("falls back to the text when a tool error has no structured error", () => {
    const response: JsonRpcResponse = {
      jsonrpc: "2.0", id: 4,
      result: { isError: true, content: [{ type: "text", text: "Input validation error" }] },
    };
    expect(classify(response)).toMatchObject({ kind: "tool_error", message: "Input validation error", code: null });
  });
});

describe("postMcp", () => {
  it("sends the protocol header and key, and returns the parsed body", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ jsonrpc: "2.0", id: 1, result: {} }), { status: 200 }));
    const outcome = await postMcp("key-123", { jsonrpc: "2.0", id: 1, method: "tools/list" }, fetchMock as unknown as typeof fetch);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/mcp");
    const headers = init.headers as Record<string, string>;
    expect(headers["X-API-Key"]).toBe("key-123");
    expect(headers["MCP-Protocol-Version"]).toBe(PROTOCOL_VERSION);
    expect(outcome.status).toBe(200);
    expect(outcome.json).toEqual({ jsonrpc: "2.0", id: 1, result: {} });
  });

  it("accepts the empty 202 reply to a notification", async () => {
    const fetchMock = vi.fn(async () => new Response("", { status: 202 }));
    const outcome = await postMcp("k", { jsonrpc: "2.0", method: "notifications/initialized" }, fetchMock as unknown as typeof fetch);
    expect(outcome).toMatchObject({ status: 202, json: null });
  });
});
