"""MCP tool behaviour over JSON-RPC: results follow the MCP shape, idempotency, state, deadlines."""

from tests.conftest import KEY_OPERATOR, KEY_READER, call_tool, rpc


async def test_tools_list_returns_five_schema_described_tools(client):
    body = (await rpc(client, KEY_READER, "tools/list")).json()
    tools = body["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "search_cases",
        "get_case",
        "add_case_note",
        "close_case",
        "simulate_remote_call",
    }
    assert all(t["inputSchema"]["additionalProperties"] is False for t in tools)


async def test_search_returns_tenant_summaries_in_mcp_shape(client):
    result = await call_tool(
        client, KEY_READER, "search_cases", {"query": "payment", "status": "open"}
    )
    assert result["isError"] is False
    assert result["structuredContent"]["count"] == 1
    assert result["structuredContent"]["cases"][0]["case_id"] == "CASE-1001"
    assert result["content"][0]["type"] == "text"


async def test_get_case_returns_the_case_with_its_notes(client):
    await call_tool(
        client,
        KEY_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1002", "body": "Relay queue checked", "idempotency_key": "n-100"},
    )
    result = await call_tool(client, KEY_READER, "get_case", {"case_id": "CASE-1002"})
    case = result["structuredContent"]["case"]
    assert case["case_id"] == "CASE-1002"
    assert [n["body"] for n in case["notes"]] == ["Relay queue checked"]


async def test_reader_cannot_write_and_the_denial_is_an_authorization_error(client):
    result = await call_tool(
        client,
        KEY_READER,
        "add_case_note",
        {"case_id": "CASE-1001", "body": "hi there", "idempotency_key": "r-1"},
    )
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "authorization"


async def test_add_note_is_created_then_replayed_with_the_same_key(client):
    args = {"case_id": "CASE-1003", "body": "Pagination tested", "idempotency_key": "idem-1"}
    first = await call_tool(client, KEY_OPERATOR, "add_case_note", args)
    second = await call_tool(client, KEY_OPERATOR, "add_case_note", args)
    assert first["structuredContent"]["replayed"] is False
    assert second["structuredContent"]["replayed"] is True
    assert second["structuredContent"]["note_id"] == first["structuredContent"]["note_id"]
    case = (await call_tool(client, KEY_READER, "get_case", {"case_id": "CASE-1003"}))[
        "structuredContent"
    ]["case"]
    assert len(case["notes"]) == 1  # the replay did not write a second note


async def test_reusing_a_key_with_a_different_payload_is_a_conflict(client):
    await call_tool(
        client,
        KEY_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1003", "body": "first body", "idempotency_key": "idem-2"},
    )
    result = await call_tool(
        client,
        KEY_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1003", "body": "other body", "idempotency_key": "idem-2"},
    )
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "conflict"


async def test_close_case_moves_open_to_closed_once(client):
    args = {
        "case_id": "CASE-1008",
        "resolution": "Tolerance agreed with partner.",
        "idempotency_key": "close-8",
    }
    first = await call_tool(client, KEY_OPERATOR, "close_case", args)
    assert first["isError"] is False
    again = await call_tool(
        client, KEY_OPERATOR, "close_case", {**args, "idempotency_key": "close-8b"}
    )
    assert again["isError"] is True
    assert again["structuredContent"]["error"]["code"] == "conflict"


async def test_unknown_case_is_not_found(client):
    result = await call_tool(client, KEY_READER, "get_case", {"case_id": "CASE-9999"})
    assert result["structuredContent"]["error"]["code"] == "not_found"


async def test_unknown_tool_is_refused(client):
    result = await call_tool(client, KEY_OPERATOR, "delete_everything", {})
    assert result["isError"] is True


async def test_schema_violation_is_reported_as_an_error_result_not_a_transport_error(client):
    response = await rpc(
        client, KEY_READER, "tools/call", {"name": "get_case", "arguments": {"case_id": "bad"}}
    )
    assert response.status_code == 200
    assert response.json()["result"]["isError"] is True


async def test_timeout_is_bounded_by_retries_and_reported_with_attempts(client):
    result = await call_tool(
        client,
        KEY_OPERATOR,
        "simulate_remote_call",
        {"scenario": "slow", "deadline_ms": 600, "max_retries": 2},
    )
    error = result["structuredContent"]["error"]
    assert error["code"] == "dependency_timeout"
    assert error["retryable"] is True
    assert len(error["attempts"]) == 3


async def test_flaky_dependency_succeeds_on_a_bounded_retry(client):
    result = await call_tool(
        client,
        KEY_OPERATOR,
        "simulate_remote_call",
        {"scenario": "flaky_once", "deadline_ms": 1000, "max_retries": 1},
    )
    payload = result["structuredContent"]
    assert result["isError"] is False
    assert payload["final_outcome"] == "succeeded"
    assert [a["outcome"] for a in payload["attempts"]] == ["timeout", "succeeded"]


async def test_unknown_outcome_is_reported_and_not_retried(client):
    result = await call_tool(
        client,
        KEY_OPERATOR,
        "simulate_remote_call",
        {"scenario": "unknown_outcome", "deadline_ms": 500, "max_retries": 2},
    )
    error = result["structuredContent"]["error"]
    assert error["code"] == "unknown_remote_outcome"
    assert error["retryable"] is False
    assert len(error["attempts"]) == 1


async def test_resources_read_and_prompts_render_for_the_tenant(client):
    read = (
        await rpc(client, KEY_READER, "resources/read", {"uri": "case://cases/CASE-1006"})
    ).json()
    assert "SSO login loop" in read["result"]["contents"][0]["text"]
    prompt = (
        await rpc(
            client,
            KEY_READER,
            "prompts/get",
            {"name": "triage_case", "arguments": {"case_id": "CASE-1006"}},
        )
    ).json()
    assert "<untrusted_case_data>" in prompt["result"]["messages"][0]["content"]["text"]


async def test_resource_for_another_tenant_is_not_found(client):
    response = (
        await rpc(client, KEY_READER, "resources/read", {"uri": "case://cases/CASE-2001"})
    ).json()
    assert "error" in response


async def test_governance_resource_lists_roles_and_side_effects(client):
    body = (
        await rpc(
            client, KEY_READER, "resources/read", {"uri": "policy://governance/tool-catalogue"}
        )
    ).json()
    text = body["result"]["contents"][0]["text"]
    assert '"deny_by_default": true' in text
    assert '"required_role": "operator"' in text
