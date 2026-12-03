export type Role = "reader" | "operator";

export interface Session {
  tenant_id: string;
  caller_id: string;
  role: Role;
}

export interface ToolSummary {
  name: string;
  description: string;
  required_role: Role;
  side_effect: boolean;
  idempotent: boolean;
  input_schema: { properties?: Record<string, { description?: string; type?: string; enum?: string[] }>; required?: string[] };
}

export interface ResourceSummary {
  uri: string;
  name: string;
  description: string;
  mime_type: string;
}

export interface PromptSummary {
  name: string;
  description: string;
  arguments: string[];
}

export interface Capabilities {
  server_name: string;
  server_version: string;
  protocol_version: string;
  policy_version: string;
  transport: string;
  endpoint: string;
  tools: ToolSummary[];
  resources: ResourceSummary[];
  resource_templates: ResourceSummary[];
  prompts: PromptSummary[];
}

export interface CaseSummary {
  case_id: string;
  title: string;
  status: "open" | "closed";
  priority: "low" | "normal" | "high";
  note_count: number;
  opened_at: string;
}

export interface AuditEvent {
  id: number;
  caller_id: string;
  request_id: string;
  action: string;
  target: string;
  outcome: string;
  policy_version: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface TaxonomyEntry {
  category: string;
  retryable: boolean;
  http_status: number;
  meaning: string;
}

export interface ApiError {
  error: { code: string; message: string };
  request_id: string;
}

export interface ToolContent {
  type: string;
  text?: string;
}

export interface ToolResult {
  content: ToolContent[];
  structuredContent?: Record<string, unknown>;
  isError?: boolean;
}

export interface JsonRpcResponse {
  jsonrpc: "2.0";
  id: number | string | null;
  result?: unknown;
  error?: { code: number; message: string; data?: unknown };
}

export interface Exchange {
  id: number;
  method: string;
  httpStatus: number;
  milliseconds: number;
  request: unknown;
  response: unknown;
  at: string;
}
