"""Resources: the caller's tenant case index and individual cases. Tenant comes from the credential."""

import json
import re

from mcp.types import Resource, ResourceTemplate

from ...contracts import Principal
from ...services import Services

INDEX_URI = "case://cases"
CASE_URI = re.compile(r"^case://cases/(CASE-[0-9]{4})$")

RESOURCES = [
    Resource(
        uri=INDEX_URI,
        name="case-index",
        title="Tenant case index",
        description="Summaries of cases in the caller's tenant. Tenant is taken from the credential.",
        mimeType="application/json",
    )
]
TEMPLATES = [
    ResourceTemplate(
        uriTemplate="case://cases/{case_id}",
        name="case",
        title="Tenant case",
        description="One case in the caller's tenant, including notes. Other tenants resolve to not found.",
        mimeType="application/json",
    )
]


def matches(uri: str) -> bool:
    return uri == INDEX_URI or CASE_URI.match(uri) is not None


async def read(services: Services, principal: Principal, uri: str) -> str:
    if uri == INDEX_URI:
        rows = await services.store.list_cases(
            principal.tenant_id, status=None, query=None, limit=50
        )
        return json.dumps(
            {
                "cases": [
                    {k: row[k] for k in ("case_id", "title", "status", "priority")} for row in rows
                ]
            },
            default=str,
        )
    match = CASE_URI.match(uri)
    if match is None:
        raise LookupError("Unknown resource")
    case = await services.store.get_case(principal.tenant_id, match.group(1))
    if case is None:
        raise LookupError("Case not found")
    return json.dumps(case, default=str)
