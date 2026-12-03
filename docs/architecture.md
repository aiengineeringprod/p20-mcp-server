# Architecture

**Request path.** A client POSTs one JSON-RPC message to `/mcp`. The FastAPI dependency `authenticate`
verifies `X-API-Key` and sets the principal in a contextvar. `McpPassthrough` forwards the raw ASGI
exchange to `StreamableHTTPSessionManager`, which runs in stateless JSON mode.

**Call path (`app/mcp/server.py`).** For `tools/call`, in order: identity present → tool known → role
allowed (deny by default, audited on denial) → concurrency cap → tool execution under its own deadline
→ audit event → reply. Tool failures are returned as results with `isError: true` and a taxonomy code.

**Layers.**
- `contracts.py`: Principal, error taxonomy, REST models.
- `policy.py`: role matrix and redaction helpers.
- `resilience.py`: total deadline, per-attempt budget, bounded retry for read-only calls, unknown outcome.
- `store.py`: tenant-scoped SQL, transactional idempotency under an advisory lock, audit writes.
- `mcp/tools`, `mcp/resources`, `mcp/prompts`: one module per tool, resource or prompt group.
- `main.py`: REST routes, the documented `POST /mcp` operation, metrics and the allowlisted source endpoint.

**Idempotency.** `(tenant, tool, key)` is locked with `pg_advisory_xact_lock`. The stored request
fingerprint decides replay or conflict. Only successful mutations are stored, so a refused request can
be retried with the same key.

**Failure semantics.** Read-only timeouts retry up to the bound within the deadline. Side-effect timeouts
are not retried. An unknown outcome is reported as `unknown_remote_outcome` and is not retried.

**Telemetry.** One OpenTelemetry span per tool call (exported to Jaeger when configured). Prometheus
counters and histograms are operator-only at `/metrics`. The audit trail is queryable per tenant at
`/api/v1/audit`.
