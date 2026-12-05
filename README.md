# P20 | Governed MCP Server

## Run with Docker Compose (primary path)

```bash
cp .env.example .env                                  # then fill in the three values
# Generate each value locally, for example: openssl rand -hex 32
docker compose up --build -d
curl -s http://127.0.0.1:8220/health/ready            # {"status":"ready"}
open http://127.0.0.1:5220                            # the console; connect with P20_OPERATOR_KEY
```

UI: `http://127.0.0.1:5220` · API and Swagger: `http://127.0.0.1:8220/docs` · MCP endpoint: `POST http://127.0.0.1:8220/mcp` · Jaeger: `http://127.0.0.1:16706`.

> **Verification status:** fresh Compose configuration, image builds, backend and UI
> tests, readiness, HTTP and browser checks are recorded in the
> [portfolio registry](../project-status.json). The original native-only run remains
> historical evidence in [docs/verification.md](docs/verification.md).
> Live Azure deployment and inference remain unverified.

## Screenshots

| | |
|---|---|
| ![Capabilities](docs/screenshots/capabilities.png) | ![Tool console with JSON-RPC exchange](docs/screenshots/tool-console.png) |
| Capability list from the server registries | Tool console: deadline, retry and exchange frames |
| ![Cases and audit](docs/screenshots/cases-audit.png) | ![Knowledge base](docs/screenshots/knowledge-base.png) |
| Tenant cases and the audit trail | About this Project |
| ![Code explained](docs/screenshots/code-explained.png) | ![API explorer](docs/screenshots/api-explorer.png) |
| Allowlisted source | Live OpenAPI operations and Swagger UI |
| ![Check my understanding](docs/screenshots/understanding.png) | ![Mobile](docs/screenshots/mobile.png) |
| Seven questions per track, graded | Phone width, no horizontal scroll |

## What it does

A Model Context Protocol server built on the official `mcp` Python SDK, mounted in FastAPI.

- **Tools** (one module each): `search_cases`, `get_case` (reader); `add_case_note`, `close_case`,
  `simulate_remote_call` (operator). Inputs are Pydantic models with `extra=forbid`.
- **Resources**: `case://cases`, template `case://cases/{case_id}`, `policy://governance/tool-catalogue`.
- **Prompts**: `triage_case`, `handoff_summary`. Case text is fenced as untrusted data.
- **Transport**: streamable HTTP in stateless JSON mode at `POST /mcp`. No session header is needed.
- **Governance**: tenant and role come from `X-API-Key`, never from arguments. Deny by default.
  Side-effect tools take an `idempotency_key`. Every call writes an audit event.
- **Results**: MCP shape (`content`, `structuredContent`, `isError`) with the shared error taxonomy.

## Architecture

```
client (MCP SDK, console, curl)
   │  POST /mcp  (JSON-RPC 2.0, X-API-Key)
   ▼
FastAPI ── authenticate ─► Principal(tenant, caller, role) in a request contextvar
   │
   └─► StreamableHTTPSessionManager (stateless) ─► mcp.Server
           ├─ role policy (deny by default) ─► tool module ─► Store (tenant-scoped SQL)
           ├─ deadline + bounded retry (read-only only) ─► unknown outcome never retried
           └─ audit event per call ─► audit_events
   REST: /api/v1/{session,capabilities,cases,audit,taxonomy,code}, /health, /metrics (operator)
```

Details: [docs/architecture.md](docs/architecture.md), decisions in [docs/ADR](docs/ADR).

## Local run without Docker (what was verified here)

```bash
cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[test]'
export DATABASE_URL=postgresql+asyncpg://p20:<password>@127.0.0.1:5432/p20
export AUTH_KEYS='{"<operator-key>":{"tenant_id":"learning-lab","caller_id":"local-engineer","role":"operator"}}'
uvicorn app.main:app --host 127.0.0.1 --port 8220
cd ../frontend && npm ci && P20_API_URL=http://127.0.0.1:8220 npm run dev -- --port 5220
```

The database schema is applied at startup (`app/schema.sql`, mirrored to `deploy/init.sql`) and the
fixtures are seeded idempotently.

## Tests

```bash
# Backend: unit + API + MCP client-session tests (needs a database whose name contains p20_test)
cd backend && TEST_DATABASE_URL=postgresql+asyncpg://p20:<password>@127.0.0.1:5432/p20_test python -m pytest -q
# Frontend: typecheck, Vitest, build
cd frontend && npm run typecheck && npm test && npm run build
# End-to-end with screenshots (API and UI running; P20_OPERATOR_KEY set)
cd frontend && P20_OPERATOR_KEY=<operator-key> npm run test:e2e
# Compose test profile
docker compose --profile test run --rm tests && docker compose --profile test run --rm ui-tests
```

Counts and results are in [docs/verification.md](docs/verification.md).

## Security

- **Authentication:** `X-API-Key` only. Keys are compared in constant time. The local keys are generated
  into `.env`, which is git-ignored. `.env.example` contains placeholders only.
- **Authorization:** deny by default. Role is checked before any tool body runs. A denial is audited.
- **Tenant isolation:** every query filters by the key's tenant. A cross-tenant id returns the same
  `not_found` as a missing one.
- **Untrusted content:** case text, notes and prompt arguments are data. Prompts fence them and say
  not to follow instructions inside them. Policy is enforced outside the model.
- **Input validation:** closed schemas, length and pattern limits, and no echo of user values in errors.
- **Privacy:** audit records actor, action, target, outcome and policy version. It never stores note
  bodies. Metrics and span labels do not carry tenant text.
- **Threat model (summary):** spoofing → key check; tampering → typed inputs and idempotency fingerprints;
  repudiation → audit per call; information disclosure → tenant scoping and redacted audit; denial of
  service → concurrency cap and deadlines; elevation of privilege → role policy and no tenant in args.
- **Residual risks:** keys are static shared secrets; the audit write is not atomic with the mutation;
  stale in-progress idempotency rows are not reconciled; no rate limiting per caller; no TLS inside
  Compose (terminate TLS at the edge).

## Troubleshooting

- `401 AUTHENTICATION_REQUIRED`: the key does not match `AUTH_KEYS`. Check `.env` and the API container.
- `503 DATABASE_UNAVAILABLE` on `/health/ready`: the database is down or `DATABASE_URL` is wrong.
- `authorization` on a tool: you used the reader key for an operator tool. This is intended.
- `dependency_timeout` from `simulate_remote_call`: raise `deadline_ms` or `max_retries`; read the attempt list.
- Vitest jsdom failures: the path contains a colon. Run tests from a copy without `:` in the path.
- Docker `info` cannot connect: start Docker Desktop; compose cannot run without the daemon.

## Known limitations and deferred controls

- No LLM inference: this MCP slice does not call a model, so the Azure OpenAI adapter is out of scope.
  LangChain and LangGraph are not used.
- Live Azure, Azure deployment and the Bicep file were not exercised. `deploy/azure/main.bicep` is a sketch.
- No benchmark claims: no load test or p50/p95/p99 numbers are published.
- Simulated dependency only. Real downstream systems and their reconciliation are deferred.
- Stateless mode: no server-sent event stream (GET /mcp returns 405), no server-initiated requests.
- Authentication is static API keys, not OAuth. Production needs an identity provider.

<!-- COMPOSE_CI:START -->
## Portable Compose CI

The [Compose CI workflow](.github/workflows/compose-ci.yml) runs on pull requests,
pushes to `main`/`master`, and manual dispatch. It builds images, executes backend
and frontend tests, starts a fresh fixture stack, and checks readiness, OpenAPI
and Swagger through the UI proxy.
This reference project also runs Playwright scenarios; install frontend dependencies and Chromium before running locally.

Run the same checks from this project directory:

```bash
python3 .github/scripts/compose_ci.py --project-id p20 --browser
```

CI generates temporary credentials from `.env.example`; it does not read or
overwrite your `.env`. It removes only its own temporary Compose stack and volumes.
Safe summaries, redacted logs and available browser screenshots are written to
`ci-artifacts/` (git-ignored). No Azure credentials or paid model calls are required.

Workflow presence/configuration validation is not a hosted CI success claim,
live Azure verification or production certification.
<!-- COMPOSE_CI:END -->
