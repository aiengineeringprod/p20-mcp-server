"""Tool: close an open case with a resolution. Side effect, operator role, idempotent by key."""

import hashlib
import json

from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ...contracts import Principal
from ...services import Services
from ..results import fail, invalid_input, ok
from .base import CASE_ID_PATTERN, IDEMPOTENCY_KEY_PATTERN, ToolMeta


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(pattern=CASE_ID_PATTERN)
    resolution: str = Field(min_length=5, max_length=300, description="Why the case is closed.")
    idempotency_key: str = Field(pattern=IDEMPOTENCY_KEY_PATTERN)


META = ToolMeta(
    name="close_case",
    description=(
        "Close an open case in the caller's tenant with a resolution. Side effect: requires operator "
        "role. Only open to closed is allowed; closing a closed case is a conflict."
    ),
    required_role="operator",
    side_effect=True,
    idempotent=True,
    input_model=Input,
)


async def run(services: Services, principal: Principal, arguments: dict) -> CallToolResult:
    try:
        args = Input.model_validate(arguments)
    except ValidationError as exc:
        return invalid_input(exc)
    fingerprint = hashlib.sha256(
        json.dumps(
            {"case_id": args.case_id, "resolution": args.resolution}, sort_keys=True
        ).encode()
    ).hexdigest()
    status, result = await services.store.run_idempotent(
        principal.tenant_id,
        META.name,
        args.idempotency_key,
        fingerprint,
        services.store.close_case_mutation(principal.tenant_id, args.case_id, args.resolution),
    )
    if status == "conflict":
        return fail("conflict", "Idempotency key was already used with a different payload")
    if status == "not_found":
        return fail("not_found", "Case not found")
    if status == "invalid_state":
        return fail("conflict", "Only an open case can be closed", current_status=result["status"])
    return ok({**result, "replayed": status == "replayed"})
