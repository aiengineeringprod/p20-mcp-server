"""Shared fixtures. DB tests need TEST_DATABASE_URL pointing at a database whose name contains p20_test.

Test keys are fixed values that exist only in this file. They are not deployment secrets.
"""

import asyncio
import os
import socket
import threading
import time

import httpx
import pytest
import sqlalchemy
import uvicorn
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.contracts import Principal
from app.main import create_app

KEY_OPERATOR = "test-operator-key-0123456789abcdef"
KEY_READER = "test-reader-key-0123456789abcdef00"
KEY_OTHER_OPERATOR = "test-other-operator-key-0123456789ab"
KEY_OTHER_READER = "test-other-reader-key-0123456789abcd"


def auth_keys() -> dict[str, Principal]:
    return {
        KEY_OPERATOR: Principal(tenant_id="learning-lab", caller_id="op-engineer", role="operator"),
        KEY_READER: Principal(tenant_id="learning-lab", caller_id="reader-analyst", role="reader"),
        KEY_OTHER_OPERATOR: Principal(
            tenant_id="other-tenant", caller_id="other-op", role="operator"
        ),
        KEY_OTHER_READER: Principal(
            tenant_id="other-tenant", caller_id="other-reader", role="reader"
        ),
    }


@pytest.fixture(scope="session")
def db_url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; DB tests skipped")
    if "p20_test" not in url:
        raise RuntimeError("TEST_DATABASE_URL must name a database containing p20_test")
    return url


def make_settings(url: str) -> Settings:
    return Settings(database_url=url, auth_keys=auth_keys())


async def reset_database(url: str) -> None:
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.execute(
            sqlalchemy.text(
                "DROP TABLE IF EXISTS audit_events, idempotency_records, case_notes, cases CASCADE"
            )
        )
    await engine.dispose()


@pytest.fixture
async def app(db_url):
    """Run the application lifespan in its own task, as uvicorn does, so the MCP session manager's
    task group is entered and exited in the same task."""
    await reset_database(db_url)
    application = create_app(make_settings(db_url))
    started = asyncio.Event()
    stop = asyncio.Event()

    async def run_lifespan():
        async with application.router.lifespan_context(application):
            started.set()
            await stop.wait()

    task = asyncio.create_task(run_lifespan())
    waiter = asyncio.create_task(started.wait())
    await asyncio.wait({task, waiter}, return_when=asyncio.FIRST_COMPLETED)
    waiter.cancel()
    if task.done():
        task.result()  # surface a startup failure
    yield application
    stop.set()
    await task


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


MCP_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "MCP-Protocol-Version": "2025-06-18",
}


async def rpc(
    client: httpx.AsyncClient,
    key: str | None,
    method: str,
    params: dict | None = None,
    request_id: int = 1,
) -> httpx.Response:
    headers = dict(MCP_HEADERS)
    if key is not None:
        headers["X-API-Key"] = key
    body = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        body["params"] = params
    return await client.post("/mcp", json=body, headers=headers)


async def call_tool(client, key: str, name: str, arguments: dict) -> dict:
    response = await rpc(client, key, "tools/call", {"name": name, "arguments": arguments})
    assert response.status_code == 200, response.text
    return response.json()["result"]


@pytest.fixture
def live_server(db_url):
    """Run the real app under uvicorn in a background thread, for the official MCP client test."""
    reset_sync = _run_sync_reset(db_url)
    assert reset_sync is None
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    application = create_app(make_settings(db_url))
    server = uvicorn.Server(
        uvicorn.Config(application, host="127.0.0.1", port=port, log_level="warning", lifespan="on")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("live MCP server did not start")
    yield f"http://127.0.0.1:{port}/mcp"
    server.should_exit = True
    thread.join(timeout=10)


def _run_sync_reset(url: str):
    import asyncio

    asyncio.run(reset_database(url))
    return None
