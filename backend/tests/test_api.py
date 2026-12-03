"""API contract tests over the REST routes and the documented /mcp operation. Requires a test DB."""

from tests.conftest import KEY_OPERATOR, KEY_READER, call_tool, rpc


async def test_health_is_public_and_ready_checks_the_database(client):
    assert (await client.get("/health/live")).json()["status"] == "alive"
    assert (await client.get("/health/ready")).json() == {"status": "ready"}


async def test_missing_or_wrong_key_returns_the_shared_error_envelope(client):
    missing = await client.get("/api/v1/session")
    assert missing.status_code == 401
    body = missing.json()
    assert body["error"]["code"] == "AUTHENTICATION_REQUIRED"
    assert body["request_id"]
    wrong = await client.get("/api/v1/session", headers={"X-API-Key": "x" * 40})
    assert wrong.status_code == 401


async def test_mcp_endpoint_rejects_requests_without_a_key(client):
    response = await rpc(client, None, "tools/list")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


async def test_session_reports_tenant_and_role_from_the_credential(client):
    body = (await client.get("/api/v1/session", headers={"X-API-Key": KEY_READER})).json()
    assert body == {"tenant_id": "learning-lab", "caller_id": "reader-analyst", "role": "reader"}


async def test_capabilities_list_tools_resources_and_prompts(client):
    body = (await client.get("/api/v1/capabilities", headers={"X-API-Key": KEY_READER})).json()
    assert body["protocol_version"] == "2025-06-18"
    assert body["endpoint"] == "/mcp"
    assert {tool["name"] for tool in body["tools"]} >= {"search_cases", "close_case"}
    assert {r["uri"] for r in body["resources"]} >= {"case://cases"}
    assert {p["name"] for p in body["prompts"]} == {"triage_case", "handoff_summary"}


async def test_cases_endpoint_is_tenant_scoped(client):
    rows = (await client.get("/api/v1/cases?limit=50", headers={"X-API-Key": KEY_READER})).json()
    ids = {row["case_id"] for row in rows}
    assert "CASE-1001" in ids
    assert not any(case_id.startswith("CASE-2") for case_id in ids)


async def test_audit_is_operator_only(client):
    denied = await client.get("/api/v1/audit", headers={"X-API-Key": KEY_READER})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "OPERATOR_REQUIRED"
    allowed = await client.get("/api/v1/audit", headers={"X-API-Key": KEY_OPERATOR})
    assert allowed.status_code == 200


async def test_metrics_are_operator_only_and_show_tool_counters(client):
    await call_tool(client, KEY_READER, "search_cases", {"query": "payment"})
    assert (await client.get("/metrics", headers={"X-API-Key": KEY_READER})).status_code == 403
    text = (await client.get("/metrics", headers={"X-API-Key": KEY_OPERATOR})).text
    assert "p20_tool_calls" in text


async def test_taxonomy_lists_every_category_with_retry_flags(client):
    rows = (await client.get("/api/v1/taxonomy", headers={"X-API-Key": KEY_READER})).json()
    by_name = {row["category"]: row for row in rows}
    assert by_name["dependency_timeout"]["retryable"] is True
    assert by_name["unknown_remote_outcome"]["retryable"] is False


async def test_openapi_documents_the_mcp_endpoint_and_every_operation_has_a_summary(client):
    spec = (await client.get("/openapi.json")).json()
    assert "post" in spec["paths"]["/mcp"]
    assert "examples" in spec["paths"]["/mcp"]["post"]["requestBody"]["content"]["application/json"]
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            assert operation.get("summary"), f"{method} {path} has no summary"
            assert operation.get("tags"), f"{method} {path} has no tag"


async def test_code_endpoint_serves_allowlisted_modules_only(client):
    ok = (await client.get("/api/v1/code/policy", headers={"X-API-Key": KEY_READER})).json()
    assert "def role_allows" in ok["source"]
    missing = await client.get("/api/v1/code/config", headers={"X-API-Key": KEY_READER})
    assert missing.status_code == 404
