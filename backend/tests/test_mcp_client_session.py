"""End-to-end: the official MCP Python client session talks to the live server over streamable HTTP."""

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from tests.conftest import KEY_OPERATOR, KEY_READER


async def test_client_session_lists_capabilities_and_calls_tools(live_server):
    headers = {"X-API-Key": KEY_OPERATOR}
    async with streamablehttp_client(live_server, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.serverInfo.name == "p20-governed-mcp"
            assert init.capabilities.tools is not None
            tools = await session.list_tools()
            assert {t.name for t in tools.tools} >= {
                "search_cases",
                "add_case_note",
                "simulate_remote_call",
            }

            search = await session.call_tool("search_cases", {"query": "payment"})
            assert search.isError is False
            assert search.structuredContent["count"] == 1

            written = await session.call_tool(
                "add_case_note",
                {
                    "case_id": "CASE-1004",
                    "body": "Client session note",
                    "idempotency_key": "client-1",
                },
            )
            assert written.isError is False

            resources = await session.list_resources()
            assert "case://cases" in {str(r.uri) for r in resources.resources}
            contents = await session.read_resource("case://cases/CASE-1004")
            assert "Client session note" in contents.contents[0].text

            prompts = await session.list_prompts()
            assert {p.name for p in prompts.prompts} == {"triage_case", "handoff_summary"}
            prompt = await session.get_prompt("triage_case", {"case_id": "CASE-1004"})
            assert "<untrusted_case_data>" in prompt.messages[0].content.text


async def test_client_session_reader_is_refused_writes_with_is_error(live_server):
    async with streamablehttp_client(live_server, headers={"X-API-Key": KEY_READER}) as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "simulate_remote_call", {"scenario": "ok", "deadline_ms": 500, "max_retries": 0}
            )
            assert result.isError is True


async def test_bad_key_is_refused_before_any_mcp_message(live_server):
    """Authentication happens at the HTTP edge: a wrong key never reaches the MCP session."""
    async with httpx.AsyncClient() as http:
        response = await http.post(
            live_server,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            headers={
                "X-API-Key": "wrong-key-value-xxxxxxxxxxxxxxxxxxxx",
                "Accept": "application/json, text/event-stream",
            },
        )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
