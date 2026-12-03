import type { JsonRpcResponse, ToolResult } from "./types";

export const PROTOCOL_VERSION = "2025-06-18";

let nextId = 1;

/** Build a JSON-RPC 2.0 request. The id increases for each call in this browser session. */
export function buildRequest(method: string, params?: Record<string, unknown>, id?: number) {
  const body: { jsonrpc: "2.0"; id: number; method: string; params?: Record<string, unknown> } = {
    jsonrpc: "2.0",
    id: id ?? nextId++,
    method,
  };
  if (params !== undefined) body.params = params;
  return body;
}

export type ParsedArguments = { ok: true; value: Record<string, unknown> } | { ok: false; error: string };

/** Parse the console's argument editor. Only a JSON object is accepted. */
export function parseArguments(text: string): ParsedArguments {
  let value: unknown;
  try {
    value = JSON.parse(text || "{}");
  } catch {
    return { ok: false, error: "Arguments must be valid JSON" };
  }
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    return { ok: false, error: "Arguments must be a JSON object" };
  }
  return { ok: true, value: value as Record<string, unknown> };
}

export interface Classified {
  kind: "success" | "tool_error" | "protocol_error";
  code: string | null;
  message: string;
  retryable: boolean | null;
}

/** Classify a JSON-RPC response: protocol errors, tool errors (isError) or success. */
export function classify(response: JsonRpcResponse): Classified {
  if (response.error) {
    return { kind: "protocol_error", code: String(response.error.code), message: response.error.message, retryable: null };
  }
  const result = response.result as ToolResult | undefined;
  if (result && result.isError) {
    const error = (result.structuredContent?.error ?? {}) as { code?: string; message?: string; retryable?: boolean };
    const text = result.content?.find((item) => item.type === "text")?.text ?? "";
    return {
      kind: "tool_error",
      code: error.code ?? null,
      message: error.message ?? text,
      retryable: typeof error.retryable === "boolean" ? error.retryable : null,
    };
  }
  return { kind: "success", code: null, message: "Completed", retryable: null };
}

/** POST one JSON-RPC message to the stateless streamable HTTP endpoint. */
export async function postMcp(apiKey: string, body: unknown, fetchImpl: typeof fetch = fetch) {
  const started = performance.now();
  const response = await fetchImpl("/mcp", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      "MCP-Protocol-Version": PROTOCOL_VERSION,
      "X-API-Key": apiKey,
    },
    body: JSON.stringify(body),
  });
  // Notifications get an empty 202 reply; anything else is JSON.
  const text = await response.text();
  const json = text ? (JSON.parse(text) as unknown) : null;
  return { status: response.status, json, milliseconds: Math.round(performance.now() - started) };
}
