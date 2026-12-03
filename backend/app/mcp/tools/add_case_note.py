"""Tool: append a note to a case. Side effect, operator role, idempotent by Idempotency-Key."""

import hashlib
import json

from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ...contracts import Principal
from ...services import Services
from ..results import fail, invalid_input, ok
from .base import CASE_ID_PATTERN, IDEMPOTENCY_KEY_PATTERN, ToolMeta


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(pattern=CASE_ID_PATTERN)
    body: str = Field(
        min_length=1, max_length=1000, description="Note text. Stored as tenant data."
    )
    idempotency_key: str = Field(
        pattern=IDEMPOTENCY_KEY_PATTERN, description="Reuse only for retries."
    )

    @field_validator("body")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("body must contain text")
        return value


META = ToolMeta(
    name="add_case_note",
    description=(
        "Append a note to a case in the caller's tenant. Side effect: requires operator role. "
        "Replaying the same idempotency_key and payload returns the stored result; reusing the key "
        "with a different payload is a conflict."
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
        json.dumps({"case_id": args.case_id, "body": args.body}, sort_keys=True).encode()
    ).hexdigest()
    status, result = await services.store.run_idempotent(
        principal.tenant_id,
        META.name,
        args.idempotency_key,
        fingerprint,
        services.store.add_note_mutation(
            principal.tenant_id, principal.caller_id, args.case_id, args.body
        ),
    )
    if status == "conflict":
        return fail("conflict", "Idempotency key was already used with a different payload")
    if status == "not_found":
        return fail("not_found", "Case not found")
    return ok({**result, "replayed": status == "replayed", "content_provenance": "caller-note"})
