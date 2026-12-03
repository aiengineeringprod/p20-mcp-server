"""Request-scoped identity. Set by the HTTP layer after X-API-Key is verified; read by handlers.

Tenant and role never come from tool arguments or model output.
"""

from contextvars import ContextVar

from ..contracts import Principal

current_principal: ContextVar[Principal | None] = ContextVar("current_principal", default=None)
current_request_id: ContextVar[str] = ContextVar("current_request_id", default="")
