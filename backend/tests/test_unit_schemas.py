"""Unit tests: input schema boundaries. Each row is a positive, negative or boundary case."""

import pytest
from pydantic import ValidationError

from app.mcp.tools.add_case_note import Input as NoteInput
from app.mcp.tools.close_case import Input as CloseInput
from app.mcp.tools.get_case import Input as GetInput
from app.mcp.tools.search_cases import Input as SearchInput
from app.mcp.tools.simulate_remote_call import Input as SimInput

VALID_NOTE = {"case_id": "CASE-1001", "body": "ok", "idempotency_key": "k.1-A"}


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (SearchInput, {"query": "a"}),  # positive: minimum query
        (SearchInput, {"query": "x" * 120, "limit": 20}),  # boundary: max query, max limit
        (SearchInput, {"query": "a", "status": "closed", "limit": 1}),  # boundary: min limit
        (GetInput, {"case_id": "CASE-0000"}),  # boundary: lowest pattern value
        (NoteInput, {**VALID_NOTE, "body": "y" * 1000}),  # boundary: max body
        (
            SimInput,
            {"scenario": "ok", "deadline_ms": 50, "max_retries": 0},
        ),  # boundary: min budgets
        (
            SimInput,
            {"scenario": "unknown_outcome", "deadline_ms": 2000, "max_retries": 2},
        ),  # max budgets
        (
            CloseInput,
            {"case_id": "CASE-1001", "resolution": "fixed.", "idempotency_key": "close-1"},
        ),
    ],
)
def test_valid_boundary_inputs_are_accepted(model, payload):
    model.model_validate(payload)


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (SearchInput, {}),  # negative: query required
        (SearchInput, {"query": ""}),  # boundary: empty query
        (SearchInput, {"query": "x" * 121}),  # boundary: over max query
        (SearchInput, {"query": "a", "limit": 0}),  # boundary: below min limit
        (SearchInput, {"query": "a", "limit": 21}),  # boundary: above max limit
        (SearchInput, {"query": "a", "status": "deleted"}),  # negative: unknown enum
        (SearchInput, {"query": "a", "tenant_id": "other-tenant"}),  # tenant cannot come from input
        (GetInput, {"case_id": "1001"}),  # negative: wrong pattern
        (GetInput, {"case_id": "CASE-100"}),  # boundary: too few digits
        (NoteInput, {**VALID_NOTE, "body": ""}),  # boundary: empty body
        (NoteInput, {**VALID_NOTE, "body": "   "}),  # negative: whitespace only
        (NoteInput, {**VALID_NOTE, "body": "z" * 1001}),  # boundary: over max body
        (NoteInput, {**VALID_NOTE, "idempotency_key": "has space"}),  # negative: key charset
        (NoteInput, {**VALID_NOTE, "idempotency_key": "k" * 129}),  # boundary: key too long
        (
            CloseInput,
            {"case_id": "CASE-1001", "resolution": "fix", "idempotency_key": "c"},
        ),  # boundary: short reason
        (SimInput, {"scenario": "explode"}),  # negative: unknown scenario
        (SimInput, {"scenario": "ok", "deadline_ms": 49}),  # boundary: below min deadline
        (SimInput, {"scenario": "ok", "deadline_ms": 2001}),  # boundary: above max deadline
        (SimInput, {"scenario": "ok", "max_retries": 3}),  # boundary: above max retries
    ],
)
def test_invalid_inputs_are_rejected(model, payload):
    with pytest.raises(ValidationError):
        model.model_validate(payload)
