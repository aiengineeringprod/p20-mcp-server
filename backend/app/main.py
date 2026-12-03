import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.exc import SQLAlchemyError

from .config import POLICY_VERSION, SERVER_NAME, SERVER_VERSION, Settings
from .contracts import (
    CONTRACT_VERSION,
    ERROR_TAXONOMY,
    AuditEvent,
    Capabilities,
    CaseSummary,
    DomainError,
    ErrorResponse,
    HealthStatus,
    Principal,
    PromptSummary,
    ResourceSummary,
    Session,
    TaxonomyEntry,
    ToolSummary,
)
from .mcp import resources as mcp_resources
from .mcp.context import current_principal, current_request_id
from .mcp.prompts import PROMPT_MODULES
from .mcp.server import build_server
from .mcp.tools import TOOL_MODULES
from .mcp.transport import McpPassthrough, make_session_manager
from .services import Services
from .store import Store
from .telemetry import configure_tracing

logger = logging.getLogger("p20")
api_key = APIKeyHeader(name="X-API-Key", auto_error=False)
PROTOCOL_VERSION = "2025-06-18"
TRANSPORT = "streamable-http (stateless, JSON responses)"

SOURCE_MODULES = {
    "contracts": "contracts.py",
    "policy": "policy.py",
    "resilience": "resilience.py",
    "context": "mcp/context.py",
    "results": "mcp/results.py",
    "server": "mcp/server.py",
    "transport": "mcp/transport.py",
    "tool_search_cases": "mcp/tools/search_cases.py",
    "tool_add_case_note": "mcp/tools/add_case_note.py",
    "tool_simulate": "mcp/tools/simulate_remote_call.py",
    "resources_cases": "mcp/resources/cases.py",
    "prompt_triage": "mcp/prompts/triage_case.py",
    "store": "store.py",
    "main": "main.py",
}


async def authenticate(request: Request, key: Annotated[str | None, Depends(api_key)]) -> Principal:
    """Verify X-API-Key and bind identity for the rest of this request."""
    if key:
        for configured, principal in request.app.state.settings.auth_keys.items():
            if hmac.compare_digest(key, configured):
                current_principal.set(principal)
                current_request_id.set(request.state.request_id)
                return principal
    raise DomainError(401, "AUTHENTICATION_REQUIRED", "Provide a valid X-API-Key")


Identity = Annotated[Principal, Depends(authenticate)]


def require_role(principal: Principal, role: Literal["operator"]) -> None:
    if principal.role != role:
        raise DomainError(403, "OPERATOR_REQUIRED", f"This operation requires the {role} role")


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configured = settings or Settings.from_env()
        store = Store(configured.database_url, POLICY_VERSION)
        services = Services(settings=configured, store=store)
        app.state.settings = configured
        app.state.services = services
        app.state.mcp_manager = make_session_manager(build_server(services))
        provider = configure_tracing()
        try:
            await store.initialize()
            await store.seed()
            async with app.state.mcp_manager.run():
                yield
        finally:
            await store.close()
            provider.shutdown()

    app = FastAPI(
        title="P20 | Governed MCP Server",
        version=SERVER_VERSION,
        description=(
            "A Model Context Protocol server built on the official `mcp` SDK. The MCP endpoint is "
            "POST /mcp (streamable HTTP, JSON-RPC 2.0), documented below as an operation. The REST routes "
            "describe the same capabilities, audit trail and error taxonomy. Every call requires "
            "X-API-Key. Tenant and role come from the key, never from tool arguments. Side-effect tools "
            "take an idempotency_key. Errors use {error:{code,message}, request_id}."
        ),
        lifespan=lifespan,
        responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429, 500)},
        swagger_ui_parameters={"persistAuthorization": False},
        openapi_tags=[
            {
                "name": "MCP",
                "description": "The Model Context Protocol endpoint (JSON-RPC 2.0 over HTTP).",
            },
            {
                "name": "Capabilities",
                "description": "Tools, resources and prompts the server advertises.",
            },
            {"name": "Cases", "description": "Tenant-scoped case data for the console."},
            {"name": "Audit", "description": "Operator-only audit events for the caller's tenant."},
            {"name": "Contracts", "description": "Error taxonomy and contract version."},
            {"name": "Knowledge", "description": "Allowlisted learning source."},
            {"name": "Operations", "description": "Health, readiness and metrics."},
            {"name": "Session", "description": "Authenticated identity."},
        ],
    )

    @app.middleware("http")
    async def correlation(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    def error_response(request: Request, status: int, code: str, message: str):
        return JSONResponse(
            status_code=status,
            content={
                "error": {"code": code, "message": message},
                "request_id": getattr(request.state, "request_id", str(uuid4())),
            },
        )

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        logger.warning("request_rejected code=%s request_id=%s", exc.code, request.state.request_id)
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Never echo request input: tool and prompt arguments are user content.
        fields = ", ".join(".".join(map(str, error["loc"])) for error in exc.errors())
        return error_response(request, 422, "VALIDATION_FAILED", f"Invalid fields: {fields}")

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception):
        logger.error(
            "request_failed type=%s request_id=%s", type(exc).__name__, request.state.request_id
        )
        return error_response(request, 500, "INTERNAL_FAILURE", "See server logs using request_id")

    @app.get(
        "/health/live", tags=["Operations"], summary="Process liveness", response_model=HealthStatus
    )
    async def live() -> HealthStatus:
        return HealthStatus(status="alive", version=SERVER_VERSION, contract=CONTRACT_VERSION)

    @app.get("/health/ready", tags=["Operations"], summary="Database readiness")
    async def ready(request: Request) -> dict[str, str]:
        try:
            await request.app.state.services.store.ready()
        except (SQLAlchemyError, OSError, TimeoutError) as exc:
            logger.error("readiness_failed type=%s", type(exc).__name__)
            raise DomainError(503, "DATABASE_UNAVAILABLE", "Database is not ready") from exc
        return {"status": "ready"}

    @app.post(
        "/mcp",
        tags=["MCP"],
        summary="MCP endpoint (streamable HTTP, JSON-RPC 2.0)",
        description=(
            "Send one JSON-RPC 2.0 message per POST. Supported methods include initialize, tools/list, "
            "tools/call, resources/list, resources/templates/list, resources/read, prompts/list and "
            "prompts/get. The server runs stateless with JSON responses, so no session header is needed. "
            "Requires X-API-Key. Tool failures return a result with isError=true, not a transport error. "
            "GET (server-sent event stream) is not offered in this stateless mode and returns 405."
        ),
        responses={
            200: {
                "description": "JSON-RPC response. Tool outcomes are inside result.content and isError."
            },
            401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key"},
        },
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "examples": {
                            "tools_list": {
                                "summary": "List tools",
                                "value": {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                            },
                            "search_cases": {
                                "summary": "Call search_cases",
                                "value": {
                                    "jsonrpc": "2.0",
                                    "id": 2,
                                    "method": "tools/call",
                                    "params": {
                                        "name": "search_cases",
                                        "arguments": {
                                            "query": "payment",
                                            "status": "open",
                                            "limit": 5,
                                        },
                                    },
                                },
                            },
                        }
                    }
                },
            }
        },
    )
    async def mcp_endpoint(request: Request, principal: Identity) -> Response:
        return McpPassthrough(request.app.state.mcp_manager)

    @app.get(
        "/api/v1/session",
        tags=["Session"],
        summary="Authenticated identity",
        response_model=Session,
        responses={401: {"model": ErrorResponse}},
    )
    async def session(principal: Identity) -> Session:
        return Session(
            tenant_id=principal.tenant_id, caller_id=principal.caller_id, role=principal.role
        )

    @app.get(
        "/api/v1/capabilities",
        tags=["Capabilities"],
        summary="Tools, resources and prompts the MCP server advertises",
        response_model=Capabilities,
    )
    async def capabilities(principal: Identity) -> Capabilities:
        return Capabilities(
            server_name=SERVER_NAME,
            server_version=SERVER_VERSION,
            protocol_version=PROTOCOL_VERSION,
            policy_version=POLICY_VERSION,
            transport=TRANSPORT,
            endpoint="/mcp",
            tools=[ToolSummary(**module.META.summary()) for module in TOOL_MODULES],
            resources=[
                ResourceSummary(
                    uri=str(r.uri),
                    name=r.name,
                    description=r.description or "",
                    mime_type=r.mimeType or "",
                )
                for r in mcp_resources.list_resources()
            ],
            resource_templates=[
                ResourceSummary(
                    uri=t.uriTemplate,
                    name=t.name,
                    description=t.description or "",
                    mime_type=t.mimeType or "",
                )
                for t in mcp_resources.list_templates()
            ],
            prompts=[
                PromptSummary(
                    name=m.PROMPT.name,
                    description=m.PROMPT.description or "",
                    arguments=[a.name for a in (m.PROMPT.arguments or [])],
                )
                for m in PROMPT_MODULES
            ],
        )

    @app.get(
        "/api/v1/cases",
        tags=["Cases"],
        summary="Cases in the caller's tenant",
        response_model=list[CaseSummary],
    )
    async def list_cases(
        request: Request,
        principal: Identity,
        status: Annotated[Literal["open", "closed", "any"], Query()] = "any",
        q: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
        limit: Annotated[int, Query(ge=1, le=50)] = 20,
    ) -> list[CaseSummary]:
        rows = await request.app.state.services.store.list_cases(
            principal.tenant_id, status=None if status == "any" else status, query=q, limit=limit
        )
        return [CaseSummary(**row) for row in rows]

    @app.get(
        "/api/v1/audit",
        tags=["Audit"],
        summary="Audit events for the caller's tenant (operator only)",
        response_model=list[AuditEvent],
        responses={403: {"model": ErrorResponse}},
    )
    async def audit(
        request: Request,
        principal: Identity,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> list[AuditEvent]:
        require_role(principal, "operator")
        rows = await request.app.state.services.store.list_audit(principal.tenant_id, limit)
        return [AuditEvent(**row) for row in rows]

    @app.get(
        "/api/v1/taxonomy",
        tags=["Contracts"],
        summary="Normalised error taxonomy",
        response_model=list[TaxonomyEntry],
    )
    async def taxonomy(principal: Identity) -> list[TaxonomyEntry]:
        return [
            TaxonomyEntry(category=c, retryable=r, http_status=s, meaning=m)
            for c, (r, s, m) in ERROR_TAXONOMY.items()
        ]

    @app.get("/metrics", tags=["Operations"], summary="Operator-only Prometheus metrics")
    async def metrics(principal: Identity) -> Response:
        require_role(principal, "operator")
        return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})

    @app.get("/api/v1/code/{module}", tags=["Knowledge"], summary="Allowlisted learning source")
    async def code(module: str, principal: Identity) -> dict[str, str]:
        if module not in SOURCE_MODULES:
            raise DomainError(
                404, "MODULE_NOT_FOUND", f"Choose one of: {', '.join(SOURCE_MODULES)}"
            )
        path = Path(__file__).parent / SOURCE_MODULES[module]
        return {"module": f"app/{SOURCE_MODULES[module]}", "source": path.read_text()}

    return app


app = create_app()
