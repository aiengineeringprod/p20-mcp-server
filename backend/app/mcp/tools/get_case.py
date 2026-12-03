"""Tool: read one case with its notes. Read-only, reader role. Out-of-tenant ids look like not_found."""

from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ...contracts import Principal
from ...services import Services
from ..results import fail, invalid_input, ok
from .base import CASE_ID_PATTERN, ToolMeta


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(
        pattern=CASE_ID_PATTERN, description="Case identifier, for example CASE-1001."
    )


META = ToolMeta(
    name="get_case",
    description="Read one support case and its notes from the caller's tenant. Read-only.",
    required_role="reader",
    side_effect=False,
    idempotent=True,
    input_model=Input,
)


async def run(services: Services, principal: Principal, arguments: dict) -> CallToolResult:
    try:
        args = Input.model_validate(arguments)
    except ValidationError as exc:
        return invalid_input(exc)
    case = await services.store.get_case(principal.tenant_id, args.case_id)
    if case is None:
        return fail("not_found", "Case not found")
    return ok({"case": case, "content_provenance": "tenant-case-data"})
