"""Versioned contracts shared by the REST API and the MCP tool layer."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.0.0"
Role = Literal["reader", "operator"]

# category -> (retryable, http_status, meaning). Every error in REST and MCP uses one of these.
ERROR_TAXONOMY: dict[str, tuple[bool, int, str]] = {
    "validation": (False, 422, "Input failed its schema or a business rule. Fix the request."),
    "authentication": (False, 401, "No valid X-API-Key was presented."),
    "authorization": (False, 403, "The caller's role is not allowed to use this capability."),
    "not_found": (
        False,
        404,
        "Unknown or out-of-tenant resource. Cross-tenant reads look like this.",
    ),
    "conflict": (False, 409, "Idempotency key reused with a different payload, or invalid state."),
    "rate_limit": (True, 429, "Concurrency limit reached. Retry later with backoff."),
    "dependency_timeout": (True, 504, "A dependency missed its deadline. Safe to retry reads."),
    "unknown_remote_outcome": (
        False,
        502,
        "A side effect may have happened. Reconcile, do not retry.",
    ),
    "internal": (False, 500, "Unexpected local failure. See logs by request_id."),
}


class DomainError(Exception):
    """Raised by REST code paths; converted to the shared error envelope."""

    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(f"{status}:{code}")


class Principal(BaseModel):
    """Identity resolved from X-API-Key. Tenant identity never comes from tool arguments."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tenant_id: str = Field(min_length=1, max_length=64)
    caller_id: str = Field(min_length=1, max_length=64)
    role: Role


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    """Shared REST error envelope: {"error": {"code", "message"}, "request_id"}."""

    error: ErrorBody
    request_id: str


class TaxonomyEntry(BaseModel):
    category: str
    retryable: bool
    http_status: int
    meaning: str


class ToolSummary(BaseModel):
    name: str
    description: str
    required_role: Role
    side_effect: bool
    idempotent: bool
    input_schema: dict


class ResourceSummary(BaseModel):
    uri: str
    name: str
    description: str
    mime_type: str


class PromptSummary(BaseModel):
    name: str
    description: str
    arguments: list[str]


class Capabilities(BaseModel):
    """What the MCP server advertises, as seen through REST. Mirrors the MCP initialize result."""

    server_name: str
    server_version: str
    protocol_version: str
    policy_version: str
    transport: str
    endpoint: str
    tools: list[ToolSummary]
    resources: list[ResourceSummary]
    resource_templates: list[ResourceSummary]
    prompts: list[PromptSummary]


class Session(BaseModel):
    tenant_id: str
    caller_id: str
    role: Role


class CaseSummary(BaseModel):
    case_id: str
    title: str
    status: Literal["open", "closed"]
    priority: Literal["low", "normal", "high"]
    note_count: int
    opened_at: datetime


class AuditEvent(BaseModel):
    id: int
    caller_id: str
    request_id: str
    action: str
    target: str
    outcome: str
    policy_version: str
    detail: dict
    created_at: datetime


class HealthStatus(BaseModel):
    status: str
    version: str
    contract: str
