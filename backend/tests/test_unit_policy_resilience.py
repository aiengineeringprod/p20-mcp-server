"""Unit tests: deny-by-default role policy and deadline/retry/unknown-outcome semantics."""

import asyncio

import pytest

from app import policy
from app.contracts import Principal
from app.resilience import UnknownOutcome, run_with_budget


def principal(role: str) -> Principal:
    return Principal(tenant_id="learning-lab", caller_id="c", role=role)


@pytest.mark.parametrize(
    ("role", "required", "allowed"),
    [
        ("reader", "reader", True),
        ("operator", "reader", True),
        ("operator", "operator", True),
        ("reader", "operator", False),  # deny by default for writes
    ],
)
def test_role_matrix(role, required, allowed):
    assert policy.role_allows(principal(role), required) is allowed


def test_redaction_keeps_length_and_digest_only():
    redacted = policy.redact_text("secret note body")
    assert redacted["chars"] == len("secret note body")
    assert "secret" not in str(redacted)


async def test_success_on_first_attempt_is_not_retried():
    calls = []

    async def op(index):
        calls.append(index)
        return "value"

    value, final, attempts = await run_with_budget(
        op, deadline_ms=500, max_retries=2, retry_safe=True
    )
    assert (value, final, len(attempts)) == ("value", "succeeded", 1)
    assert calls == [0]


async def test_timeouts_are_retried_up_to_the_bound_then_stop():
    calls = []

    async def op(index):
        calls.append(index)
        await asyncio.sleep(10)

    value, final, attempts = await run_with_budget(
        op, deadline_ms=600, max_retries=2, retry_safe=True
    )
    assert value is None
    assert final == "dependency_timeout"
    assert len(calls) == 3 == len(attempts)  # 1 attempt + 2 retries, never more


async def test_retry_unsafe_operation_is_not_retried_after_timeout():
    calls = []

    async def op(index):
        calls.append(index)
        await asyncio.sleep(10)

    _, final, attempts = await run_with_budget(op, deadline_ms=600, max_retries=2, retry_safe=False)
    assert final == "dependency_timeout"
    assert len(calls) == 1 == len(attempts)


async def test_flaky_first_attempt_then_success_within_budget():
    async def op(index):
        if index == 0:
            await asyncio.sleep(10)
        return "ok"

    value, final, attempts = await run_with_budget(
        op, deadline_ms=1000, max_retries=1, retry_safe=True
    )
    assert (value, final) == ("ok", "succeeded")
    assert [a.outcome for a in attempts] == ["timeout", "succeeded"]


async def test_unknown_outcome_is_reported_and_never_retried():
    calls = []

    async def op(index):
        calls.append(index)
        raise UnknownOutcome()

    value, final, attempts = await run_with_budget(
        op, deadline_ms=500, max_retries=2, retry_safe=True
    )
    assert value is None
    assert final == "unknown_remote_outcome"
    assert len(calls) == 1
    assert attempts[0].outcome == "unknown_outcome"


async def test_total_deadline_is_never_exceeded_by_much():
    async def op(index):
        await asyncio.sleep(10)

    started = asyncio.get_running_loop().time()
    await run_with_budget(op, deadline_ms=300, max_retries=2, retry_safe=True)
    elapsed = asyncio.get_running_loop().time() - started
    assert elapsed < 0.6
