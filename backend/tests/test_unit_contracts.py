"""Unit tests: contracts, error taxonomy and MCP result shapes. No database."""

import json

import pytest
from pydantic import ValidationError

from app.contracts import ERROR_TAXONOMY, Principal
from app.mcp.results import fail, ok
from app.mcp.tools import TOOL_MODULES


def test_principal_rejects_unknown_role_and_extra_fields():
    with pytest.raises(ValidationError):
        Principal(tenant_id="t", caller_id="c", role="admin")
    with pytest.raises(ValidationError):
        Principal(tenant_id="t", caller_id="c", role="reader", extra="x")


def test_principal_rejects_empty_identity():
    with pytest.raises(ValidationError):
        Principal(tenant_id="", caller_id="c", role="reader")


def test_taxonomy_retry_flags_match_the_prd_semantics():
    assert ERROR_TAXONOMY["dependency_timeout"][0] is True
    assert ERROR_TAXONOMY["rate_limit"][0] is True
    assert ERROR_TAXONOMY["unknown_remote_outcome"][0] is False  # never retried blindly
    assert ERROR_TAXONOMY["authorization"][0] is False
    assert set(ERROR_TAXONOMY) >= {
        "validation",
        "authentication",
        "authorization",
        "conflict",
        "dependency_timeout",
        "rate_limit",
        "unknown_remote_outcome",
        "internal",
        "not_found",
    }


def test_ok_result_has_mcp_shape_and_is_not_an_error():
    result = ok({"count": 2})
    assert result.isError is False
    assert result.structuredContent == {"count": 2}
    assert json.loads(result.content[0].text) == {"count": 2}


def test_fail_result_carries_code_retry_flag_and_is_an_error():
    result = fail("dependency_timeout", "slow")
    assert result.isError is True
    error = result.structuredContent["error"]
    assert error["code"] == "dependency_timeout"
    assert error["retryable"] is True
    assert json.loads(result.content[0].text)["error"]["code"] == "dependency_timeout"


def test_fail_rejects_codes_outside_the_taxonomy():
    with pytest.raises(ValueError):
        fail("made_up_code", "nope")


def test_every_tool_declares_a_role_and_a_closed_input_schema():
    for module in TOOL_MODULES:
        meta = module.META
        assert meta.required_role in {"reader", "operator"}
        schema = meta.tool().inputSchema
        assert schema["type"] == "object"
        assert schema.get("additionalProperties") is False, meta.name
        assert meta.description
