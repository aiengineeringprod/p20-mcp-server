"""Resource: the machine-readable tool governance catalogue (roles, side effects, idempotency)."""

import json

from mcp.types import Resource

from ...config import POLICY_VERSION
from ...contracts import Principal
from ...services import Services
from ..tools import catalogue

POLICY_URI = "policy://governance/tool-catalogue"

RESOURCES = [
    Resource(
        uri=POLICY_URI,
        name="tool-catalogue",
        title="Tool governance catalogue",
        description="Every tool with its required role, side-effect flag and idempotency rule.",
        mimeType="application/json",
    )
]
TEMPLATES: list = []


def matches(uri: str) -> bool:
    return uri == POLICY_URI


async def read(services: Services, principal: Principal, uri: str) -> str:
    return json.dumps(
        {"policy_version": POLICY_VERSION, "deny_by_default": True, "tools": catalogue()},
        indent=2,
    )
