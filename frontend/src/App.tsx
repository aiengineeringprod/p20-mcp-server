import { useCallback, useState } from "react";
import type { FormEvent } from "react";
import { Activity, BookOpen, Braces, CircleHelp, Code2, Info, Layers, LogOut, Plug, ShieldCheck, Terminal, X } from "lucide-react";
import { apiFetch, ApiFailure } from "./api";
import ApiExplorer from "./ApiExplorer";
import CasesAudit from "./CasesAudit";
import Capabilities from "./Capabilities";
import Console from "./Console";
import Knowledge from "./Knowledge";
import Quiz from "./Quiz";
import BookLink from "./BookLink";
import { buildRequest, PROTOCOL_VERSION, postMcp } from "./jsonrpc";
import type { Capabilities as CapabilitiesData, Exchange, Session } from "./types";

const workspacePages = ["Capabilities", "Tool Console", "Cases & Audit"];
const knowledgePages = ["About this Project", "From the Book", "Code Explained", "Tools & Frameworks", "Term Glossary", "API Explorer"];
// Pages that need no API connection.
const openPages = ["About this Project", "Tools & Frameworks", "Term Glossary", "API Explorer", "Check My Understanding"];
const pageIcons: Record<string, typeof Info> = {
  Capabilities: Plug, "Tool Console": Terminal, "Cases & Audit": Activity,
  "About this Project": Info, "Code Explained": Code2, "Tools & Frameworks": Layers,
  "Term Glossary": BookOpen, "API Explorer": Braces, "Check My Understanding": CircleHelp,
};

export default function App() {
  const [page, setPage] = useState("Capabilities");
  const [apiKey, setApiKey] = useState("");
  const [keyDraft, setKeyDraft] = useState("");
  const [session, setSession] = useState<Session | null>(null);
  const [capabilities, setCapabilities] = useState<CapabilitiesData | null>(null);
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [module, setModule] = useState("tool_add_case_note");
  const [source, setSource] = useState("");
  const [refreshToken, setRefreshToken] = useState(0);

  const record = useCallback((exchange: Exchange) => {
    setExchanges((previous) => [exchange, ...previous].slice(0, 30));
    setRefreshToken((value) => value + 1);
  }, []);

  const loadSource = useCallback(async (key: string, name: string) => {
    try {
      const body = await apiFetch<{ source: string }>(`/api/v1/code/${name}`, key);
      setSource(body.source);
    } catch (failure) {
      setSource(failure instanceof Error ? failure.message : "Could not load source");
    }
  }, []);

  const connect = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const who = await apiFetch<Session>("/api/v1/session", keyDraft);
      const caps = await apiFetch<CapabilitiesData>("/api/v1/capabilities", keyDraft);
      // Handshake for the exchange log: initialize, then the initialized notification.
      const init = buildRequest("initialize", {
        protocolVersion: PROTOCOL_VERSION, capabilities: {},
        clientInfo: { name: "p20-console", version: "1.0.0" },
      });
      const initialized = await postMcp(keyDraft, init);
      record({ id: (init as { id: number }).id, method: "initialize", httpStatus: initialized.status,
        milliseconds: initialized.milliseconds, request: init, response: initialized.json, at: new Date().toLocaleTimeString() });
      const note = buildRequest("notifications/initialized");
      const notified = await postMcp(keyDraft, note);
      record({ id: 0, method: "notifications/initialized", httpStatus: notified.status,
        milliseconds: notified.milliseconds, request: note, response: notified.json ?? "(202 Accepted, no body)", at: new Date().toLocaleTimeString() });
      setApiKey(keyDraft); setKeyDraft(""); setSession(who); setCapabilities(caps);
      void loadSource(keyDraft, module);
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : failure instanceof Error ? failure.message : "Connection failed");
    } finally { setBusy(false); }
  };

  const disconnect = () => {
    setApiKey(""); setSession(null); setCapabilities(null); setExchanges([]); setSource(""); setError("");
  };

  const nav = (label: string, sub = false) => {
    const Icon = pageIcons[label] ?? Info;
    return <button key={label} className={`nav-item ${page === label ? "active" : ""} ${sub ? "sub" : ""}`}
      aria-current={page === label ? "page" : undefined} onClick={() => setPage(label)}>
      <Icon size={17} /><span>{label}</span>{page === label && <span className="nav-indicator" />}</button>;
  };

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-icon"><ShieldCheck size={23} /></div><div>AGENT<span>ENGINEERING LABS</span></div></div>
      <div className="project-switch"><span className="project-icon">20</span><div>MCP Server<small>Volume 05 / Project 20</small></div></div>
      <nav aria-label="Main navigation">
        <span className="nav-label">WORKSPACE</span>
        {workspacePages.map((label) => nav(label))}
        <span className="nav-label knowledge-label"><BookOpen size={13} /> KNOWLEDGE BASE</span>
        {knowledgePages.map((label) => nav(label, true))}
      </nav>
      <div className="sidebar-bottom">
        {nav("Check My Understanding")}
        <div className="environment"><span className={`connection-dot ${session ? "online" : ""}`} />
          <div>{session ? "Connected workspace" : "Workspace disconnected"}<small>{session ? `${session.tenant_id} · ${session.role}` : "Connect with your API key"}</small></div>
          {session && <button className="icon-button" aria-label="Disconnect" onClick={disconnect}><LogOut size={15} /></button>}</div>
      </div>
    </aside>
    <div className="main-shell">
      <header className="topbar"><div>Projects / <span>P20</span> / <strong>{page}</strong></div>
        <span className="top-label"><ShieldCheck size={14} /> Deny by default</span></header>
      <main>
        {error && <div className="error-banner" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}
        {!session && !openPages.includes(page) && <form className="connection-card card" onSubmit={(event) => { void connect(event); }}>
          <div><strong>Connect to your workspace</strong><p>Use P20_OPERATOR_KEY or P20_READER_KEY from your local .env. The key stays in memory and is cleared on refresh.</p></div>
          <label className="sr-only" htmlFor="api-key">API key</label>
          <input id="api-key" type="password" autoComplete="off" placeholder="Enter your API key" value={keyDraft} onChange={(event) => setKeyDraft(event.target.value)} required />
          <button className="primary" disabled={busy}>{busy ? "Connecting..." : "Connect"}</button>
        </form>}

        {page === "Capabilities" && <Capabilities capabilities={capabilities} />}
        {page === "Tool Console" && <Console apiKey={apiKey} capabilities={capabilities} exchanges={exchanges} record={record} />}
        {page === "Cases & Audit" && <CasesAudit apiKey={apiKey} session={session} refreshToken={refreshToken} />}
        {["About this Project", "Term Glossary", "Tools & Frameworks", "Code Explained"].includes(page) && <Knowledge
          page={page} module={module} source={source}
          setModule={(name) => { setModule(name); void loadSource(apiKey, name); }} />}
        {page === "API Explorer" && <ApiExplorer />}
        {page === "From the Book" && <BookLink />}
        {page === "Check My Understanding" && <Quiz />}
      </main>
    </div>
  </div>;
}
