import { Braces, Layers, Plug, ShieldCheck, Sparkles } from "lucide-react";
import type { Capabilities as CapabilitiesData } from "./types";

export default function Capabilities({ capabilities }: { capabilities: CapabilitiesData | null }) {
  if (!capabilities) {
    return <section className="fade-in"><div className="card"><p>Connect to load the server's capability list.</p></div></section>;
  }
  const operatorTools = capabilities.tools.filter((tool) => tool.required_role === "operator").length;
  return <section className="fade-in">
    <div className="page-title"><div><span className="eyebrow">PROJECT 20 / MCP SERVER</span>
      <h1>What this server offers</h1>
      <p>The lists below come from the same registries the MCP list methods return. Role gates are enforced per call.</p></div>
      <span className="chapter-tag"><Plug size={14} /> {capabilities.protocol_version}</span></div>
    <div className="stat-grid">
      {[["TOOLS", String(capabilities.tools.length).padStart(2, "0"), `${operatorTools} need operator`, Layers],
        ["RESOURCES", String(capabilities.resources.length + capabilities.resource_templates.length).padStart(2, "0"), `${capabilities.resource_templates.length} templates`, Braces],
        ["PROMPTS", String(capabilities.prompts.length).padStart(2, "0"), "Untrusted text is fenced", Sparkles],
        ["POLICY", capabilities.policy_version, "Deny by default", ShieldCheck]].map(([label, value, caption, Icon]) => {
        const MetricIcon = Icon as typeof Layers;
        return <article className="stat-card" key={String(label)}><span>{String(label)}<MetricIcon size={16} /></span>
          <strong>{String(value)}</strong><small>{String(caption)}</small></article>;
      })}
    </div>
    <div className="capability-grid">
      <article className="card"><div className="card-heading"><h2>Tools</h2><span className="tag">tools/list</span></div>
        <ul className="plain-list">{capabilities.tools.map((tool) =>
          <li key={tool.name}><code>{tool.name}</code><span className={`role-pill role-${tool.required_role}`}>{tool.required_role}</span>
            {tool.side_effect && <span className="role-pill role-effect">side effect</span>}
            {tool.idempotent && <span className="role-pill role-idem">idempotent key</span>}
            <small>{tool.description}</small></li>)}</ul></article>
      <article className="card"><div className="card-heading"><h2>Resources and templates</h2><span className="tag">resources/list</span></div>
        <ul className="plain-list">{[...capabilities.resources, ...capabilities.resource_templates].map((resource) =>
          <li key={resource.uri}><code>{resource.uri}</code><small>{resource.description}</small></li>)}</ul>
        <div className="card-heading"><h2>Prompts</h2><span className="tag">prompts/list</span></div>
        <ul className="plain-list">{capabilities.prompts.map((prompt) =>
          <li key={prompt.name}><code>{prompt.name}</code><small>{prompt.description} Arguments: {prompt.arguments.join(", ") || "none"}.</small></li>)}</ul>
      </article>
    </div>
  </section>;
}
