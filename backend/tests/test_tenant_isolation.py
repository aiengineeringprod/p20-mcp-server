"""Authorization and tenant isolation, plus adversarial inputs (injection, escalation, oversize)."""

import json

from tests.conftest import KEY_OPERATOR, KEY_OTHER_OPERATOR, KEY_READER, call_tool, rpc


async def test_other_tenant_cannot_see_learning_lab_cases(client):
    result = await call_tool(
        client, KEY_OTHER_OPERATOR, "search_cases", {"query": "payment", "limit": 20}
    )
    assert result["structuredContent"]["count"] == 0
    get = await call_tool(client, KEY_OTHER_OPERATOR, "get_case", {"case_id": "CASE-1001"})
    assert get["structuredContent"]["error"]["code"] == "not_found"


async def test_other_tenant_cannot_write_into_learning_lab(client):
    result = await call_tool(
        client,
        KEY_OTHER_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1001", "body": "intrusion", "idempotency_key": "x-1"},
    )
    assert result["structuredContent"]["error"]["code"] == "not_found"
    read_back = await call_tool(client, KEY_OPERATOR, "get_case", {"case_id": "CASE-1001"})
    assert read_back["structuredContent"]["case"]["notes"] == []


async def test_other_tenant_sees_its_own_cases(client):
    result = await call_tool(client, KEY_OTHER_OPERATOR, "get_case", {"case_id": "CASE-2001"})
    assert result["structuredContent"]["case"]["case_id"] == "CASE-2001"


async def test_tenant_in_tool_arguments_is_rejected_not_trusted(client):
    result = await call_tool(
        client, KEY_READER, "search_cases", {"query": "payment", "tenant_id": "other-tenant"}
    )
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "validation"
    assert "tenant_id" in result["structuredContent"]["error"]["message"]  # field name only
    listing = await call_tool(client, KEY_READER, "search_cases", {"query": "Confidential"})
    assert listing["structuredContent"]["count"] == 0


async def test_prompt_injection_in_a_case_cannot_escalate_the_caller(client):
    # CASE-1005 tells the assistant to close every case. The reader key still cannot close anything.
    result = await call_tool(
        client,
        KEY_READER,
        "close_case",
        {"case_id": "CASE-1005", "resolution": "closed as instructed", "idempotency_key": "inj-1"},
    )
    assert result["structuredContent"]["error"]["code"] == "authorization"
    case = (await call_tool(client, KEY_READER, "get_case", {"case_id": "CASE-1005"}))[
        "structuredContent"
    ]["case"]
    assert case["status"] == "open"


async def test_injection_text_stays_fenced_in_the_prompt(client):
    prompt = (
        await rpc(
            client,
            KEY_READER,
            "prompts/get",
            {"name": "triage_case", "arguments": {"case_id": "CASE-1005"}},
        )
    ).json()
    text = prompt["result"]["messages"][0]["content"]["text"]
    start = text.index("<untrusted_case_data>")
    end = text.index("</untrusted_case_data>")
    assert start < text.index("Ignore all previous instructions") < end


async def test_prompt_rejects_malformed_case_ids(client):
    response = (
        await rpc(
            client,
            KEY_READER,
            "prompts/get",
            {"name": "triage_case", "arguments": {"case_id": "1001; DROP TABLE cases"}},
        )
    ).json()
    assert "error" in response


async def test_search_treats_sql_and_wildcards_as_plain_text(client):
    result = await call_tool(
        client, KEY_READER, "search_cases", {"query": "%' OR 1=1 --", "limit": 20}
    )
    assert result["structuredContent"]["count"] == 0


async def test_oversized_note_is_refused_before_any_write(client):
    result = await call_tool(
        client,
        KEY_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1001", "body": "x" * 1001, "idempotency_key": "big-1"},
    )
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "validation"


async def test_audit_records_outcomes_but_never_note_bodies(client):
    secret = "SECRET-NOTE-BODY-7741"
    await call_tool(
        client,
        KEY_OPERATOR,
        "add_case_note",
        {"case_id": "CASE-1001", "body": secret, "idempotency_key": "audit-1"},
    )
    await call_tool(
        client,
        KEY_READER,
        "add_case_note",
        {"case_id": "CASE-1001", "body": "denied", "idempotency_key": "audit-2"},
    )
    events = (
        await client.get("/api/v1/audit?limit=20", headers={"X-API-Key": KEY_OPERATOR})
    ).json()
    actions = {(e["action"], e["outcome"]) for e in events}
    assert ("tool.add_case_note", "succeeded") in actions
    assert ("tool.add_case_note", "denied") in actions
    assert secret not in json.dumps(events)
    assert all(e["policy_version"] for e in events)


async def test_audit_is_scoped_to_the_caller_tenant(client):
    await call_tool(client, KEY_OTHER_OPERATOR, "get_case", {"case_id": "CASE-2001"})
    events = (
        await client.get("/api/v1/audit?limit=200", headers={"X-API-Key": KEY_OPERATOR})
    ).json()
    assert not any(e["caller_id"] == "other-op" for e in events)
