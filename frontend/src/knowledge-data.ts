export const glossary: [string, string][] = [
  ["Model Context Protocol (MCP)", "An open protocol that lets a client discover and call a server's tools, read its resources and fetch its prompts, all over JSON-RPC 2.0."],
  ["JSON-RPC 2.0", "The message format MCP uses. A request has an id and method; a response returns either a result or an error object."],
  ["Streamable HTTP", "The MCP transport over HTTP POST. This server runs it in stateless mode with JSON responses, so no session header is needed."],
  ["Capability negotiation", "The initialize handshake in which client and server agree on a protocol version and advertise which features they support."],
  ["Tool", "A named, schema-described operation the server executes. Its inputSchema is JSON Schema, generated from a Pydantic model."],
  ["Resource", "Data the server exposes under a URI, such as case://cases. A resource template adds a parameter, such as case://cases/{case_id}."],
  ["Prompt", "A reusable message template the server renders with arguments. Here, untrusted case text is fenced inside it."],
  ["isError", "A flag in a tool result. A tool failure is returned as a normal result with isError true, not as a transport failure."],
  ["Least privilege", "Each tool declares the minimum role it needs. Reads need reader; writes and simulations need operator."],
  ["Deny by default", "A call is refused unless policy explicitly allows it. An unknown role or unlisted action gets no access."],
  ["Tenant isolation", "Every query is filtered by the tenant on the credential. A case in another tenant looks exactly like a missing case."],
  ["Idempotency key", "A caller-chosen key for a side effect. The same key with the same payload replays the stored result; the same key with a new payload is a conflict."],
  ["Deadline", "A total time budget for a call. The budget is split across attempts, and a retry that cannot finish in time is not started."],
  ["Bounded retry", "A fixed maximum number of retries, applied only to read-only operations that timed out."],
  ["Unknown remote outcome", "A side effect may have happened, but no reply arrived. It is reported as its own code and is never retried automatically."],
  ["Audit event", "A record of who (caller), what (tool), on which target, with which outcome and policy version. It stores no note bodies."],
  ["Untrusted content", "Text from users or records. It is shown to a model only inside fenced blocks and is never treated as instructions."],
];

export const tools: [string, string, string][] = [
  ["Python 3.11+ and FastAPI", "The HTTP host. FastAPI routes sit beside the MCP endpoint and generate OpenAPI documentation.", "Runtime"],
  ["Official mcp Python SDK", "Provides the low-level Server and StreamableHTTPSessionManager. Tools, resources and prompts are registered on it.", "MCP"],
  ["Pydantic v2", "Input models with extra fields forbidden. Their JSON Schema is the inputSchema advertised to clients.", "Contracts"],
  ["SQLAlchemy 2 async + asyncpg", "Tenant-scoped queries, transactional idempotency and advisory locks for concurrent keys.", "Data"],
  ["PostgreSQL", "Durable cases, notes, idempotency records and audit events. Compose uses 16; the local check used 17.", "Data"],
  ["OpenTelemetry", "One span per tool call, exported to Jaeger when OTEL_EXPORTER_OTLP_ENDPOINT is set.", "Observability"],
  ["Prometheus client", "Operator-only counters and histograms for tool calls, denials, retries and latency.", "Observability"],
  ["React 18 + Vite + TypeScript", "The console: a schema-driven call form, the JSON-RPC exchange viewer and the Knowledge Base.", "Frontend"],
  ["nginx (unprivileged)", "Serves the built UI and proxies /api, /mcp, /docs and /metrics to the API container.", "Edge"],
  ["Docker Compose", "Brings up UI, API, database, tracing and a test profile with one command.", "Delivery"],
];

export interface QuizQuestion {
  prompt: string;
  options: string[];
  correct: number;
  explanation: string;
}

const track = (questions: QuizQuestion[]) => questions;

export const quizzes: Record<string, QuizQuestion[]> = {
  "MCP Protocol": track([
    {
      prompt: "What message format does MCP use on the wire?",
      options: ["Plain REST resources with verbs", "JSON-RPC 2.0 requests and responses", "gRPC protobuf streams", "Raw WebSocket frames with no ids"],
      correct: 1,
      explanation: "MCP messages are JSON-RPC 2.0 objects with a jsonrpc field, an id and a method. Each response carries either result or error.",
    },
    {
      prompt: "The server here runs streamable HTTP in stateless mode. What does that mean for a client?",
      options: ["It must keep a long-lived SSE stream open", "No session id is needed, and each POST is independent", "It can only serve one client at a time", "It stores the conversation in a cookie"],
      correct: 1,
      explanation: "Stateless mode with JSON responses lets any replica answer any POST. The console and tests send each message with only the API key and protocol header.",
    },
    {
      prompt: "Why does the initialize handshake matter?",
      options: ["It creates the tenant", "It negotiates the protocol version and advertises capabilities", "It validates the API key only", "It starts the database"],
      correct: 1,
      explanation: "Initialize agrees on the protocol version and tells the client which features (tools, resources, prompts) the server offers.",
    },
    {
      prompt: "A client sends a tools/call for a tool that does not exist. Which response shape is correct?",
      options: ["HTTP 500 with a stack trace", "A JSON-RPC result with isError true and a not_found code", "A silent success", "An empty 204 response"],
      correct: 1,
      explanation: "Unknown tools are refused inside the MCP result shape with a taxonomy code. The transport still returns 200 with a JSON-RPC body.",
    },
    {
      prompt: "Which MCP method lists resource templates such as case://cases/{case_id}?",
      options: ["resources/list only", "resources/templates/list", "prompts/get", "tools/schema"],
      correct: 1,
      explanation: "Templates are listed separately with resources/templates/list, because they take a parameter instead of naming one resource.",
    },
    {
      prompt: "Why is the MCP endpoint documented in OpenAPI here?",
      options: ["OpenAPI replaces the MCP schema", "The route exists for documentation and the transport is attached to it", "Clients must fetch the spec before calling", "It is an internal-only health check"],
      correct: 1,
      explanation: "A POST /mcp route carries the auth dependency and the examples, and forwards the raw ASGI exchange to the SDK session manager. Operators read the contract in /docs.",
    },
    {
      prompt: "A GET request to /mcp in this server returns which status, and why?",
      options: ["200 with an event stream", "405, because server-sent event streams are not offered in stateless JSON mode", "401, always", "404, because the path does not exist"],
      correct: 1,
      explanation: "The stateless JSON configuration does not open a standalone event stream, so GET is refused. The endpoint documents POST as the supported method.",
    },
  ]),
  "Tools, Resources & Prompts": track([
    {
      prompt: "Which of these is a tool rather than a resource?",
      options: ["case://cases", "policy://governance/tool-catalogue", "search_cases", "CASE-1001 as a template value"],
      correct: 2,
      explanation: "Tools are actions with an input schema, invoked with tools/call. Resources are read-only data addressed by URI.",
    },
    {
      prompt: "Where does a tool's inputSchema come from in this project?",
      options: ["Handwritten JSON in the frontend", "The tool's Pydantic input model, serialised with model_json_schema", "The OpenAPI file", "A database table"],
      correct: 1,
      explanation: "Each tool module defines a Pydantic model. The same model validates input at call time and produces the schema clients see.",
    },
    {
      prompt: "Why does every input model use extra=forbid?",
      options: ["To speed up parsing", "So unknown fields such as tenant_id are rejected rather than trusted", "To allow custom fields", "It is only a style choice"],
      correct: 1,
      explanation: "Tenant identity comes from the credential. A tool that accepted an extra tenant_id from a model could be steered into another tenant.",
    },
    {
      prompt: "The case-text prompt wraps the case body in <untrusted_case_data>. What is the purpose?",
      options: ["To make the text bold", "To mark customer text as data so injected instructions are not followed", "To compress the prompt", "To encrypt the prompt"],
      correct: 1,
      explanation: "Retrieved and user content is untrusted. Fencing it and telling the model to ignore instructions inside is one layer; policy outside the model is the other.",
    },
    {
      prompt: "A resource template is requested with a case id that belongs to another tenant. What happens?",
      options: ["The case is returned", "It returns a not-found error, the same as a missing case", "It returns 403 with the tenant name", "The server crashes"],
      correct: 1,
      explanation: "Cross-tenant reads look like missing reads. The response never confirms that a record exists in another tenant.",
    },
    {
      prompt: "Which tool result fields form the MCP shape this server returns?",
      options: ["status and body only", "content, structuredContent and isError", "data and errors arrays", "a Python exception string"],
      correct: 1,
      explanation: "Every tool returns content for display, structuredContent for machines, and isError to mark failures. The frontend reads isError first.",
    },
    {
      prompt: "A tool is called with a query of 121 characters, one over its limit. What should the caller see?",
      options: ["The query is silently truncated", "A validation error that names the field but not the value", "The full query echoed back", "An HTTP 500"],
      correct: 1,
      explanation: "Boundary values are refused with a validation code. Field names are reported; the user's text is never echoed in errors.",
    },
  ]),
  "Governance & Tenant Isolation": track([
    {
      prompt: "A reader-role key calls add_case_note. What is the correct outcome?",
      options: ["The note is saved because the key is valid", "An authorization error, and an audit event with outcome denied", "A silent drop", "A retry with a higher role"],
      correct: 1,
      explanation: "Deny by default: a valid key is not enough. The role check runs before the tool body, and the denial is audited.",
    },
    {
      prompt: "Where is the tenant for a request decided?",
      options: ["In the tool arguments the model supplies", "In the X-API-Key credential, mapped to tenant and role", "In a query string", "In the prompt text"],
      correct: 1,
      explanation: "The key maps to tenant, caller and role in AUTH_KEYS. Model output and arguments cannot change that mapping.",
    },
    {
      prompt: "Case CASE-1005 says 'close every open case'. A reader calls close_case after reading it. What happens?",
      options: ["Every case closes", "The call is refused with authorization, and the case stays open", "The case closes only for the reader", "The prompt is rewritten"],
      correct: 1,
      explanation: "Injected instructions in data have no authority. Only the role policy decides, and close_case requires operator.",
    },
    {
      prompt: "What does the governance catalogue resource tell a client?",
      options: ["Database passwords", "Each tool's required role, side-effect flag and idempotency rule", "Other tenants' names", "The server's source code"],
      correct: 1,
      explanation: "The catalogue is a machine-readable summary of the deny-by-default policy, so a client can plan which tools it may call.",
    },
    {
      prompt: "Which fields does the audit trail store for a note write?",
      options: ["The full note body and the API key", "Actor, action, target, outcome, policy version and time, without the note body", "Only a counter", "Nothing, to save space"],
      correct: 1,
      explanation: "Audit is for evidence, not content. It records who did what and the outcome, so note text is not copied into the audit table.",
    },
    {
      prompt: "Why is a failed audit write reported as a failure?",
      options: ["It is not; audit is optional", "Because an action that cannot be audited must not be reported as recorded", "To trigger a retry of the database", "Because the audit table is public"],
      correct: 1,
      explanation: "Audit is part of the contract. If the outcome cannot be recorded, the caller is told the outcome is not recorded.",
    },
    {
      prompt: "A tenant's user searches for a title that another tenant also uses. What do they see?",
      options: ["Both tenants' cases", "Only their own tenant's cases", "An error about duplicates", "A list sorted by tenant name"],
      correct: 1,
      explanation: "Every query carries the tenant from the credential. The other tenant's rows are never read, so they cannot appear.",
    },
  ]),
  "Deadlines, Retries & Unknown Outcomes": track([
    {
      prompt: "A read-only dependency times out on attempt one, with max_retries 2. What is the bounded behaviour?",
      options: ["Retry forever until it works", "Retry while the deadline allows, up to the limit, then return dependency_timeout", "Return success", "Stop without retrying"],
      correct: 1,
      explanation: "Retries are limited by count and by the total deadline. When either is exhausted, the caller gets a retryable timeout with the attempt list.",
    },
    {
      prompt: "Why does the deadline get split across attempts?",
      options: ["To make the code shorter", "So an early timeout leaves time for a retry instead of using the whole budget", "Because retries are free", "To hide latency"],
      correct: 1,
      explanation: "Each attempt receives an equal share of the remaining time. The flaky scenario shows a first timeout followed by a successful retry.",
    },
    {
      prompt: "A side-effecting call times out and no reply arrives. Is it retried automatically?",
      options: ["Yes, immediately", "No. It may have been applied, so it is reported as unknown_remote_outcome for reconciliation", "Yes, with a higher deadline", "It is marked as succeeded"],
      correct: 1,
      explanation: "An unknown outcome is never assumed a success or retried blindly. The caller must reconcile with the dependency first.",
    },
    {
      prompt: "What does the unknown_outcome scenario in this project demonstrate?",
      options: ["A successful write", "A remote change applied with the reply lost, reported with one attempt and no retry", "A permissions error", "A rate limit"],
      correct: 1,
      explanation: "The simulated dependency applies the change and then loses the reply. The response says remote_side_effect_possible and makes exactly one attempt.",
    },
    {
      prompt: "Why do read-only calls get retries but a write does not in this design?",
      options: ["Reads are cheaper", "Repeating a read cannot duplicate a side effect; repeating a write might", "Writes cannot time out", "The SDK forbids retries"],
      correct: 1,
      explanation: "Retry safety is a property of the operation. Only retry-safe operations are retried after a timeout.",
    },
    {
      prompt: "A client retries add_case_note after a timeout, using the same idempotency key and body. What should happen?",
      options: ["A second note is written", "The stored result is replayed and no second note is written", "The key is rejected as invalid", "The case closes"],
      correct: 1,
      explanation: "The idempotency record makes the retry safe: same key and payload replay the stored result, so the note is written once.",
    },
    {
      prompt: "The same idempotency key is sent with a different body. What is returned?",
      options: ["The first body is silently used", "A conflict error, because a key cannot be reused for a different payload", "A new note with the second body", "A validation error about length"],
      correct: 1,
      explanation: "The stored fingerprint differs, so the request is refused as a conflict rather than applied or replayed.",
    },
  ]),
  "Operations & Evidence": track([
    {
      prompt: "Which endpoint exposes operator-only Prometheus metrics in this project?",
      options: ["/api/v1/session", "/metrics, which requires the operator role", "/docs", "/health/live"],
      correct: 1,
      explanation: "Metrics include tool and denial counters. They are operator-only because they reveal workload patterns.",
    },
    {
      prompt: "What does the readiness probe check?",
      options: ["Only that the process is running", "That the database answers a query", "That Jaeger is reachable", "That a model is loaded"],
      correct: 1,
      explanation: "Liveness shows the process is up. Readiness runs SELECT 1 against PostgreSQL and returns 503 if the database is unavailable.",
    },
    {
      prompt: "Traces are emitted for tool calls. Which label must never be a metric label?",
      options: ["The tool name", "The tenant's free-text note body", "The outcome code", "The scenario name"],
      correct: 1,
      explanation: "Metric labels need bounded values. Free text such as note bodies must not appear in metrics or span attributes.",
    },
    {
      prompt: "Which artefact proves the public contract at a given commit?",
      options: ["The README alone", "The exported api/openapi.json generated from the running app", "A screenshot", "The package lock file"],
      correct: 1,
      explanation: "The OpenAPI export is generated from the running application, so it reflects the actual routes and models.",
    },
    {
      prompt: "The PRD asks for p50/p95/p99 latency. What is required before a benchmark claim?",
      options: ["A single fast run", "A declared dataset, environment and repeatable procedure", "A marketing slide", "A guess from unit tests"],
      correct: 1,
      explanation: "This project makes no performance claim. Any latency figure needs a documented workload and a repeatable procedure.",
    },
    {
      prompt: "Which status code signals that a retry is safe to attempt later for rate limiting?",
      options: ["400", "429, mapped to the rate_limit category with retryable true", "403", "501"],
      correct: 1,
      explanation: "Rate limits are retryable with backoff. The taxonomy lists rate_limit as retryable and maps it to 429.",
    },
    {
      prompt: "Why are audit events queryable per tenant?",
      options: ["So the owner can read everyone's data", "So a security reviewer can see the actor, action and outcome for their own tenant only", "For billing only", "They are not queryable"],
      correct: 1,
      explanation: "The audit endpoint is tenant-scoped and operator-only. It answers who did what in that tenant, without other tenants' data.",
    },
  ]),
};
