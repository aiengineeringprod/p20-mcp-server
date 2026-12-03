import { useEffect, useMemo, useState } from "react";
import { Play, ShieldCheck, Terminal } from "lucide-react";
import { attemptLines, outcomeLabel, type AttemptView } from "./format";
import { buildRequest, classify, parseArguments, postMcp } from "./jsonrpc";
import type { Capabilities, Exchange, ToolSummary } from "./types";

const defaults: Record<string, Record<string, unknown>> = {
  search_cases: { query: "payment", status: "open", limit: 5 },
  get_case: { case_id: "CASE-1001" },
  add_case_note: { case_id: "CASE-1003", body: "Pagination proposal reviewed in console." },
  close_case: { case_id: "CASE-1002", resolution: "Relay fixed and mail delay verified." },
  simulate_remote_call: { scenario: "flaky_once", deadline_ms: 1000, max_retries: 1 },
};

export function withFreshKey(tool: ToolSummary, args: Record<string, unknown>, newKey: () => string) {
  if (!tool.input_schema.properties?.idempotency_key) return args;
  return { ...args, idempotency_key: newKey() };
}

export default function Console({ apiKey, capabilities, exchanges, record }: {
  apiKey: string; capabilities: Capabilities | null; exchanges: Exchange[]; record: (exchange: Exchange) => void;
}) {
  const tools = capabilities?.tools ?? [];
  const [name, setName] = useState("search_cases");
  const tool = useMemo(() => tools.find((item) => item.name === name), [tools, name]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [parseError, setParseError] = useState("");
  const [outcome, setOutcome] = useState<{ kind: string; code: string | null; message: string; retryable: boolean | null; structured: unknown; attempts: AttemptView[] } | null>(null);

  useEffect(() => {
    const base = defaults[name] ?? {};
    const seeded = tool ? withFreshKey(tool, base, () => crypto.randomUUID()) : base;
    setText(JSON.stringify(seeded, null, 2));
    setOutcome(null);
    setParseError("");
  }, [name, tool]);

  const send = async () => {
    const parsed = parseArguments(text);
    if (!parsed.ok) { setParseError(parsed.error); return; }
    setParseError(""); setBusy(true);
    const request = buildRequest("tools/call", { name, arguments: parsed.value });
    try {
      const { status, json, milliseconds } = await postMcp(apiKey, request);
      record({ id: (request as { id: number }).id, method: "tools/call", httpStatus: status, milliseconds,
        request, response: json, at: new Date().toLocaleTimeString() });
      const response = json as Parameters<typeof classify>[0];
      const result = classify(response);
      const structured = (response.result as { structuredContent?: unknown } | undefined)?.structuredContent ?? null;
      const error = ((structured as { error?: { attempts?: AttemptView[] } } | null)?.error) ?? null;
      const attempts = (structured as { attempts?: AttemptView[] } | null)?.attempts ?? error?.attempts ?? [];
      setOutcome({ kind: result.kind, code: result.code, message: result.message, retryable: result.retryable, structured, attempts });
    } catch (failure) {
      setOutcome({ kind: "transport_error", code: null, message: failure instanceof Error ? failure.message : "Request failed", retryable: null, structured: null, attempts: [] });
    } finally { setBusy(false); }
  };

  const fields = Object.entries(tool?.input_schema.properties ?? {});
  const required = new Set(tool?.input_schema.required ?? []);
  const latest = exchanges[0];

  return <section className="fade-in">
    <div className="page-title"><div><span className="eyebrow">PROJECT 20 / TOOL CALL CONSOLE</span>
      <h1>Call a tool over MCP</h1>
      <p>Each button press sends one tools/call JSON-RPC message to the real /mcp endpoint, with your key from memory. The exchange panel shows the exact frames.</p></div>
      <span className="chapter-tag"><Terminal size={14} /> Streamable HTTP</span></div>
    <div className="console-grid">
      <article className="card configuration">
        <div className="card-heading"><div><span className="eyebrow">01 / CHOOSE AND ARGUMENT</span><h2>Tool</h2></div><Play size={20} className="teal" /></div>
        <label className="purpose-label">Tool
          <select aria-label="Tool" value={name} onChange={(event) => setName(event.target.value)}>
            {tools.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}
          </select></label>
        {tool && <div className="tool-meta">
          <p>{tool.description}</p>
          <span className={`role-pill role-${tool.required_role}`}>requires {tool.required_role}</span>
          {tool.side_effect && <span className="role-pill role-effect">side effect</span>}
        </div>}
        {fields.length > 0 && <ul className="schema-fields" aria-label="Input fields">{fields.map(([field, spec]) =>
          <li key={field}><code>{field}</code>{required.has(field) && <span className="req">required</span>}<small>{spec.type}{spec.enum ? `: ${spec.enum.join(" | ")}` : ""}. {spec.description ?? ""}</small></li>)}</ul>}
        <label className="purpose-label">Arguments (JSON object)
          <textarea aria-label="Arguments" rows={8} value={text} onChange={(event) => setText(event.target.value)} spellCheck={false} /></label>
        {parseError && <p className="error-inline" role="alert">{parseError}</p>}
        <div className="boundary-note"><ShieldCheck size={15} /><p>Tenant and role come from your key, not from these arguments. Extra fields such as tenant_id are refused.</p></div>
        <button className="primary send-button" disabled={!apiKey || busy || !tool} onClick={() => { void send(); }}>
          <Play size={13} /> {busy ? "Calling..." : "Call tool"}</button>
      </article>

      <article className="card result-card" aria-live="polite">
        <div className="card-heading"><div><span className="eyebrow">02 / RESULT</span><h2>MCP result</h2></div></div>
        {!outcome && <p className="muted">No call yet. Choose a tool and press Call tool.</p>}
        {outcome && <>
          <div className={`result-banner ${outcome.kind === "success" ? "ok" : "bad"}`} role="status">
            <strong>{outcome.kind === "success" ? "isError: false" : outcome.kind === "tool_error" ? "isError: true" : outcome.kind === "protocol_error" ? "JSON-RPC error" : "Transport error"}</strong>
            {outcome.code && <span>{outcomeLabel(outcome.code)} ({outcome.code})</span>}
            {outcome.retryable !== null && <span>retryable: {String(outcome.retryable)}</span>}
            <p>{outcome.message}</p>
          </div>
          {outcome.attempts.length > 0 && <ol className="attempt-list" aria-label="Attempts">{attemptLines(outcome.attempts).map((line) => <li key={line}>{line}</li>)}</ol>}
          <pre className="source-code small"><code>{JSON.stringify(outcome.structured ?? { message: outcome.message }, null, 2)}</code></pre>
        </>}
      </article>
    </div>

    <article className="card exchange-card">
      <div className="card-heading"><div><span className="eyebrow">03 / JSON-RPC EXCHANGE</span><h2>Frames on the wire</h2></div>
        <span className="muted small">{exchanges.length} recorded this session</span></div>
      {!latest && <p className="muted">Frames appear here after the first call.</p>}
      {latest && <div className="exchange-grid">
        <div><span className="eyebrow">REQUEST {latest.httpStatus ? `· HTTP ${latest.httpStatus}` : ""}</span>
          <pre className="source-code small" aria-label="Latest request"><code>{JSON.stringify(latest.request, null, 2)}</code></pre></div>
        <div><span className="eyebrow">RESPONSE · {latest.milliseconds} ms</span>
          <pre className="source-code small" aria-label="Latest response"><code>{JSON.stringify(latest.response, null, 2)}</code></pre></div>
      </div>}
    </article>
  </section>;
}
