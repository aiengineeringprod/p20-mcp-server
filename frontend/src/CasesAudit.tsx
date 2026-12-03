import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiFetch, ApiFailure } from "./api";
import { auditOutcomeTone } from "./format";
import type { AuditEvent, CaseSummary, Session } from "./types";

export default function CasesAudit({ apiKey, session, refreshToken }: {
  apiKey: string; session: Session | null; refreshToken: number;
}) {
  const [status, setStatus] = useState<"any" | "open" | "closed">("any");
  const [query, setQuery] = useState("");
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [audit, setAudit] = useState<AuditEvent[] | null>(null);
  const [auditNote, setAuditNote] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!apiKey) return;
    const params = new URLSearchParams({ status, limit: "50" });
    if (query.trim()) params.set("q", query.trim());
    apiFetch<CaseSummary[]>(`/api/v1/cases?${params}`, apiKey)
      .then((rows) => { setCases(rows); setError(""); })
      .catch((failure: unknown) => setError(failure instanceof Error ? failure.message : "Could not load cases"));
  }, [apiKey, status, query, refreshToken]);

  useEffect(() => {
    if (!apiKey) return;
    if (session?.role !== "operator") {
      setAudit(null);
      setAuditNote("Audit evidence needs the operator role. Your key is a reader key.");
      return;
    }
    apiFetch<AuditEvent[]>("/api/v1/audit?limit=25", apiKey)
      .then((rows) => { setAudit(rows); setAuditNote(""); })
      .catch((failure: unknown) => {
        setAudit(null);
        setAuditNote(failure instanceof ApiFailure ? failure.message : "Could not load audit events");
      });
  }, [apiKey, session, refreshToken]);

  return <section className="fade-in">
    <div className="page-title"><div><span className="eyebrow">PROJECT 20 / TENANT DATA AND EVIDENCE</span>
      <h1>Cases and audit trail</h1>
      <p>Cases are scoped to your tenant. The audit trail records actor, action, target and outcome, never note bodies.</p></div>
      <span className="chapter-tag"><ShieldCheck size={14} /> Tenant scoped</span></div>
    {error && <div className="error-banner" role="alert">{error}</div>}
    <div className="filter-row">
      <label>Status<select aria-label="Status filter" value={status} onChange={(event) => setStatus(event.target.value as "any" | "open" | "closed")}>
        <option value="any">any</option><option value="open">open</option><option value="closed">closed</option></select></label>
      <label>Search<input aria-label="Search cases" value={query} maxLength={120} placeholder="payment, SSO, invoice" onChange={(event) => setQuery(event.target.value)} /></label>
    </div>
    <div className="table-wrap">
      <table className="data-table" aria-label="Cases">
        <thead><tr><th>Case</th><th>Title</th><th>Status</th><th>Priority</th><th>Notes</th></tr></thead>
        <tbody>{cases.map((row) => <tr key={row.case_id}>
          <td><code>{row.case_id}</code></td><td>{row.title}</td>
          <td><span className={`status-chip ${row.status}`}>{row.status}</span></td>
          <td>{row.priority}</td><td>{row.note_count}</td></tr>)}
          {cases.length === 0 && <tr><td colSpan={5} className="muted">No cases match.</td></tr>}</tbody>
      </table>
    </div>
    <h2 className="subhead">Audit events</h2>
    {audit ? <div className="table-wrap"><table className="data-table" aria-label="Audit events">
      <thead><tr><th>When</th><th>Caller</th><th>Action</th><th>Target</th><th>Outcome</th><th>Policy</th></tr></thead>
      <tbody>{audit.map((event) => <tr key={event.id}>
        <td>{new Date(event.created_at).toLocaleTimeString()}</td><td>{event.caller_id}</td><td><code>{event.action}</code></td>
        <td>{event.target}</td><td><span className={`status-chip ${auditOutcomeTone(event.outcome)}`}>{event.outcome}</span></td>
        <td><small>{event.policy_version}</small></td></tr>)}
        {audit.length === 0 && <tr><td colSpan={6} className="muted">No events yet. Call a tool to create one.</td></tr>}</tbody>
    </table></div> : <p className="muted">{auditNote}</p>}
  </section>;
}
