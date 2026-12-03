"""Tool: call a simulated dependency under a deadline with bounded retries.

Scenarios demonstrate the failure semantics the PRD requires:
- ok: succeeds on the first attempt.
- slow: every attempt misses the deadline. Read-only, so retries are bounded and then stop.
- flaky_once: the first attempt misses the deadline and a retry succeeds.
- unknown_outcome: the dependency applied the change but the reply was lost. Never retried.
"""

import asyncio
from typing import Literal

from mcp.types import CallToolResult
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ...contracts import Principal
from ...resilience import UnknownOutcome, run_with_budget
from ...services import Services
from ...telemetry import tool_retries
from ..results import fail, invalid_input, ok
from .base import ToolMeta


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: Literal["ok", "slow", "flaky_once", "unknown_outcome"] = Field(
        description="Which simulated dependency behaviour to exercise."
    )
    deadline_ms: int = Field(500, ge=50, le=2000, description="Total budget across attempts.")
    max_retries: int = Field(1, ge=0, le=2, description="Retries allowed after the first attempt.")


META = ToolMeta(
    name="simulate_remote_call",
    description=(
        "Exercise deadlines, bounded retries and unknown-outcome handling against a simulated "
        "dependency. Requires operator role because the unknown_outcome scenario can apply a change."
    ),
    required_role="operator",
    side_effect=True,
    idempotent=False,
    input_model=Input,
)


async def run(services: Services, principal: Principal, arguments: dict) -> CallToolResult:
    try:
        args = Input.model_validate(arguments)
    except ValidationError as exc:
        return invalid_input(exc)

    async def dependency(attempt_index: int) -> dict:
        if args.scenario == "ok":
            await asyncio.sleep(0.02)
        elif args.scenario == "slow":
            await asyncio.sleep(5)
        elif args.scenario == "flaky_once":
            await asyncio.sleep(5 if attempt_index == 0 else 0.02)
        else:  # unknown_outcome: applied remotely, reply lost
            raise UnknownOutcome()
        return {"status": "ok"}

    value, final, attempts = await run_with_budget(
        dependency,
        deadline_ms=args.deadline_ms,
        max_retries=args.max_retries,
        retry_safe=args.scenario != "unknown_outcome",
    )
    if len(attempts) > 1:
        tool_retries.labels(tool=META.name).inc(len(attempts) - 1)
    payload = {
        "scenario": args.scenario,
        "final_outcome": final,
        "attempts": [attempt.as_dict() for attempt in attempts],
        "deadline_ms": args.deadline_ms,
        "max_retries": args.max_retries,
        "remote_side_effect_possible": args.scenario == "unknown_outcome",
    }
    if final == "succeeded":
        return ok({**payload, "result": value})
    messages = {
        "dependency_timeout": "Dependency missed the deadline; retries exhausted or not safe",
        "unknown_remote_outcome": "Remote outcome unknown; reconcile before any retry",
    }
    return fail(final, messages[final], attempts=payload["attempts"], scenario=args.scenario)
