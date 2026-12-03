import { ArrowRight, BookOpen, CheckCircle2, Code2, Layers, ShieldCheck } from "lucide-react";
import { glossary, tools } from "./knowledge-data";

export const sourceModules = [
  "contracts", "policy", "resilience", "context", "results", "server", "transport",
  "tool_search_cases", "tool_add_case_note", "tool_simulate", "resources_cases", "prompt_triage", "store", "main",
] as const;

const moduleCaptions: Record<string, string> = {
  contracts: "Versioned contracts: Principal, the error taxonomy and REST response models. Tenant comes from the credential.",
  policy: "Deny-by-default role policy. The enforcement point is outside the model.",
  resilience: "One total deadline, per-attempt budgets, bounded retries for read-only operations, and unknown-outcome handling.",
  context: "Request-scoped identity set by the HTTP layer after X-API-Key is verified.",
  results: "The MCP result shape: content, structuredContent and isError, with taxonomy codes for failures.",
  server: "Builds the official mcp Server: deny-by-default call path, concurrency cap, tool spans and an audit event per call.",
  transport: "The streamable HTTP passthrough to the SDK session manager, in stateless JSON mode.",
  tool_search_cases: "A read-only tool: pydantic input model, tenant-scoped query and a summary-only result.",
  tool_add_case_note: "A side-effect tool with an idempotency key and a payload fingerprint.",
  tool_simulate: "Deadline, retry and unknown-outcome scenarios against a simulated dependency.",
  resources_cases: "Resources and templates for a tenant's cases. Other tenants resolve to not found.",
  prompt_triage: "A prompt that fences untrusted case text inside an explicit data block.",
  store: "Tenant-scoped persistence, transactional idempotency with advisory locks, and audit writes.",
  main: "FastAPI routes, the documented POST /mcp operation, the auth dependency and error envelopes.",
};

export function McpFlow() {
  const steps = ["Client", "POST /mcp", "X-API-Key", "Role policy", "Tool", "Audit + reply"];
  return <figure className="card flow-figure" aria-label="MCP request flow from client through policy to audit">
    <svg viewBox="0 0 820 170" role="img" aria-labelledby="mcp-flow-title">
      <title id="mcp-flow-title">A JSON-RPC request passes the API key check and role policy, runs one tool, then writes an audit event before the reply</title>
      <path className="flow-track" d="M70 80 H750" />
      <path className="flow-pulse" d="M70 80 H750" />
      {steps.map((label, index) => {
        const x = 70 + index * 136;
        return <g key={label}>
          <rect x={x - 56} y={58} width={112} height={44} rx={10} className={index === 3 ? "node-back" : "node-step"} />
          <text x={x} y={85} textAnchor="middle" className="svg-label">{label}</text>
        </g>;
      })}
      <text x={410} y={150} textAnchor="middle" className="svg-caption">every step is refused by default unless the credential and role allow it</text>
    </svg>
    <figcaption>One JSON-RPC message per POST. A denial is still audited; a tool failure is a normal result with isError.</figcaption>
  </figure>;
}

export function Architecture() {
  return <div className="architecture" aria-label="Four stages: authenticate, authorise, execute, record">
    {[["01", "Authenticate", "Key maps to tenant and role"], ["02", "Authorise", "Deny by default per tool"],
      ["03", "Execute", "One tool, under a deadline"], ["04", "Record", "Audit, then reply"]].map(
      ([number, title, caption], index) => <div className="arch-pair" key={number}>
        <div className={`arch-node node-${index}`}><span>{number}</span><strong>{title}</strong><small>{caption}</small></div>
        {index < 3 && <ArrowRight className="flow-arrow" size={18} />}
      </div>,
    )}
  </div>;
}

export function RetryFlow() {
  const steps = ["Attempt", "Timeout?", "Read-only?", "Budget left?", "Back off"];
  return <figure className="retry-flow card" aria-label="Retry decision loop">
    <svg viewBox="0 0 760 170" role="img" aria-labelledby="retry-title">
      <title id="retry-title">Attempt, check for timeout, check retry safety and remaining budget, then back off and retry</title>
      <path className="flow-track" d="M70 85 H690" />
      <path className="flow-pulse" d="M70 85 H690" />
      {steps.map((label, index) => {
        const x = 70 + index * 155;
        return <g key={label}>
          <rect x={x - 52} y={62} width={104} height={46} rx={10} className={index === 4 ? "node-back" : "node-step"} />
          <text x={x} y={90} textAnchor="middle" className="svg-label">{label}</text>
        </g>;
      })}
      <path className="flow-return" d="M690 118 C690 160 70 160 70 118" />
      <text x={380} y={156} textAnchor="middle" className="svg-caption">an unknown outcome stops the loop: it is never assumed successful</text>
    </svg>
    <figcaption>Only a timeout on a read-only tool loops back, and only while the deadline and retry bound allow.</figcaption>
  </figure>;
}

export default function Knowledge({ page, module, setModule, source }: {
  page: string; module: string; setModule: (module: string) => void; source: string;
}) {
  return <section className="fade-in">
    <div className="section-heading"><span className="eyebrow">KNOWLEDGE BASE / P20</span>
      <h1>{page}</h1><p>How a governed MCP server exposes tools safely, and what this slice does not claim.</p></div>
    {page === "About this Project" && <>
      <article className="hero knowledge-hero"><div><span className="pill">CHAPTER 15 / MCP</span>
        <h2>Tools and data,<br />behind one policy.<br />Every call on record.</h2>
        <p>A real MCP server built on the official Python SDK. Clients discover tools, resources and prompts over streamable HTTP. Every call is authenticated, tenant-scoped, role-checked, bounded in time and audited.</p></div>
        <ShieldCheck size={100} strokeWidth={1} /></article>
      <Architecture />
      <McpFlow />
      <RetryFlow />
      <div className="knowledge-grid">
        <article className="card"><BookOpen className="teal" /><h2>Capabilities are advertised, not assumed</h2>
          <p>Tools, resources and prompts come from the server's registries. The capabilities page reads the same registries that the MCP list methods return.</p></article>
        <article className="card"><ShieldCheck className="teal" /><h2>The model is not the policy</h2>
          <p>Tenant comes from the key, and role is checked before a tool runs. Text inside cases is fenced as data, so an injected instruction has no authority.</p></article>
        <article className="card"><Layers className="teal" /><h2>Failures are results, not silence</h2>
          <p>A tool failure returns isError with a taxonomy code and a retry flag. An unknown outcome is its own code and is never retried automatically.</p></article>
        <article className="card"><CheckCircle2 className="teal" /><h2>Evidence over claims</h2>
          <p>Every call writes an audit event without the note body. Metrics and traces are operator-only. This slice makes no benchmark or certification claim.</p></article>
      </div></>}
    {page === "Term Glossary" && <div className="glossary-grid">{glossary.map(([term, definition], index) =>
      <article className="card" key={term}><span className="term-number">{String(index + 1).padStart(2, "0")}</span>
        <h2>{term}</h2><p>{definition}</p></article>)}</div>}
    {page === "Tools & Frameworks" && <div className="tools-grid">{tools.map(([name, description, tag]) =>
      <article className="card tool-card" key={name}><span className="tag">{tag}</span><Layers size={24} className="teal" />
        <h2>{name}</h2><p>{description}</p></article>)}</div>}
    {page === "Code Explained" && <>
      <div className="card code-intro"><Code2 className="teal" /><div><h2>Read the code that is actually running</h2>
        <p>These are allowlisted backend modules, read from the API. Configuration, keys and environment files are never exposed.</p></div></div>
      <div className="tabs">{sourceModules.map((name) =>
        <button key={name} className={module === name ? "selected" : ""} onClick={() => setModule(name)}>{name}.py</button>)}</div>
      <div className="code-caption">{moduleCaptions[module]}</div>
      <pre className="source-code"><code>{source || "Connect to the API to load source."}</code></pre>
    </>}
  </section>;
}
