# ADR 0001: Stateless streamable HTTP on the low-level MCP SDK

**Status:** accepted for this slice.

**Decision.** Use `mcp.server.lowlevel.Server` with `StreamableHTTPSessionManager(stateless=True,
json_response=True)`, mounted behind FastAPI.

**Why.** Stateless requests can be served by any replica, which fits the stateless-handling requirement.
The low-level server gives explicit control of the call path, so policy, audit and error shapes are
ours rather than inferred from decorators. Each tool still uses a Pydantic model for its schema.

**Consequences.** No server-initiated requests or SSE streams (GET /mcp returns 405). Each tool module
validates its own input (`validate_input=False`) so refusals carry taxonomy codes.
