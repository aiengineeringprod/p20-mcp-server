"""Streamable HTTP transport for the MCP endpoint.

Stateless and JSON-response mode: each POST is independent, so any replica can serve it. The FastAPI
route authenticates first, then hands the request to the SDK session manager through this Response.
"""

from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.responses import Response
from starlette.types import Receive, Scope, Send


class McpPassthrough(Response):
    """A FastAPI response that forwards the raw ASGI exchange to the MCP session manager."""

    def __init__(self, manager: StreamableHTTPSessionManager):
        super().__init__(status_code=200)
        self.manager = manager

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.manager.handle_request(scope, receive, send)


def make_session_manager(server) -> StreamableHTTPSessionManager:
    return StreamableHTTPSessionManager(app=server, json_response=True, stateless=True)
