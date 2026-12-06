# Verification

## Committed-checkout reproduction (2026-12-06)

A [fresh local committed clone](../../../quality/clean-checkout-checks/20261206T073952Z-efda9f/p20/results.json)
passed **92 backend, 23 frontend and 1 browser tests**, with zero skips.
Its source matched the recorded release fingerprint; frontend dependencies were
installed from the lockfile without copying local `.env` or dependency directories.
The checkout remained clean after fixture CI. Owned Compose resources and the
temporary checkout were removed. Remote fetching, hosted Actions, cold-cache
rebuilds and live integrations remain unverified.

## Environment and honest status

| Item | Result |
|---|---|
| Docker | `docker info` could not connect to the daemon. Docker was **not** restarted. `docker compose config` and `docker compose up --build -d` were **not run**. |
| Backend | Python 3.14 venv, `mcp` 1.30.0, native PostgreSQL 17 on `127.0.0.1:55444` (test DB `p20_test`). The compose image is PostgreSQL 16, so the version differs. |
| API | `uvicorn app.main:app` on `127.0.0.1:8220`. |
| UI | Vite build served by `vite preview` on `127.0.0.1:5220`, proxying `/api`, `/mcp`, `/docs`, `/metrics` to 8220. |
| Vitest | Run from a colon-free mirror copy in the session scratchpad, because the workspace path contains a colon. |
| Azure | Not reachable here. No live Azure calls were made. No model is used by this slice. |

## Results

| Suite | Count | Result |
|---|---|---|
| Backend pytest (unit + API + tenant + MCP tools + MCP client session) | 92 | 92 passed, 0 failed |
| Backend ruff (`E501` excluded, see below) | all modules | clean |
| Frontend `tsc --noEmit` | - | clean |
| Frontend Vitest | 23 (4 files) | 23 passed, 0 failed |
| Frontend `npm run build` | - | succeeded |
| Playwright end-to-end (`node` direct) | 1 spec | passed, 8 screenshots in `docs/screenshots/` |

Ruff: `E501` (line length) was not enforced. Long string literals in the knowledge text and some descriptions
exceed 100 characters.

## Acceptance criteria mapped to tests

| PRD criterion (section 12) | Evidence |
|---|---|
| Setup and execution work from a clean checkout using documented commands | **Not verified** from a clean checkout. Native run was used. Compose was not run. |
| API contracts and configuration are versioned | `api/openapi.json` exported from the live app. `CONTRACT_VERSION` and `POLICY_VERSION` are returned by `/health/live` and `/api/v1/capabilities`. `test_schema_mirror_matches_canonical_schema` checks the schema copy. |
| At least 10 positive, negative and boundary test cases | `test_unit_schemas.py`: 8 valid boundary and 19 invalid boundary parametrized cases. `test_unit_contracts.py`, `test_mcp_tools.py`. |
| Authorization and tenant isolation tests pass | `test_tenant_isolation.py` (cross-tenant read, write, listing, resource, audit scope). `test_mcp_tools.py::test_reader_cannot_write_*`, `test_api.py::test_audit_is_operator_only`, `test_unit_policy_resilience.py::test_role_matrix`. |
| Timeout, retry and unknown-outcome behaviour demonstrated | `test_mcp_tools.py::test_timeout_is_bounded_by_retries_*`, `test_flaky_dependency_*`, `test_unknown_outcome_*`. Unit: `test_unit_policy_resilience.py`. Also shown in the UI e2e. |
| Traces and operational metrics are queryable | `/metrics` (operator) shows `p20_tool_calls`, tested in `test_metrics_are_operator_only_and_show_tool_counters`. The audit trail is queryable at `/api/v1/audit`. OpenTelemetry spans are emitted, but **Jaeger was not started and trace queries were not exercised**. |
| README includes architecture, run, test, security and troubleshooting | `README.md`. |
| Known limitations and deferred controls documented | `README.md` "Known limitations", `docs/ADR/`. |

## Additional checks

- **MCP client session** (`test_mcp_client_session.py`): the official `mcp` `ClientSession` over
  `streamablehttp_client` against a live uvicorn server, covering initialize, list and call tools,
  resources, prompts, reader refusal and an unauthenticated POST refused with 401.
- **Adversarial** (`test_tenant_isolation.py`): prompt injection in CASE-1005 cannot escalate; tenant in
  arguments is refused; SQL and LIKE wildcards are matched literally; oversize notes are refused; audit
  never contains note bodies.
- **Not verified:** load and latency percentiles, failure injection beyond the simulated dependency,
  restart and recovery of an in-flight call, and any production load profile.

## Commands used

```bash
cd backend && TEST_DATABASE_URL=postgresql+asyncpg://p20:…@127.0.0.1:55444/p20_test python -m pytest -q
cd frontend && node node_modules/typescript/bin/tsc --noEmit
# Vitest from a colon-free mirror of frontend/ (copied to the session scratchpad)
node node_modules/vitest/vitest.mjs run
cd frontend && node node_modules/vite/bin/vite.js build
cd frontend && P20_OPERATOR_KEY=… P20_BASE_URL=http://127.0.0.1:5220 node node_modules/@playwright/test/cli.js test
```
