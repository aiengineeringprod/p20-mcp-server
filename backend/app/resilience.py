"""Deadline, bounded-retry and unknown-outcome handling for calls to a dependency.

Rules:
- One total deadline covers all attempts and backoff. A retry that cannot finish inside it is not started.
- Each attempt gets an equal share of the remaining budget across the attempts still allowed, so an
  early timeout leaves time for a retry.
- Retries happen only when the operation is retry-safe (read-only) and the failure is a timeout.
- An UnknownOutcome (the request may have been applied, but no reply arrived) is never retried.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any, TypeVar

T = TypeVar("T")


class UnknownOutcome(Exception):
    """The dependency may have applied the request, but the reply was lost."""


@dataclass
class Attempt:
    number: int
    outcome: str
    latency_ms: float
    backoff_ms: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


async def run_with_budget(
    operation: Callable[[int], Awaitable[T]],
    *,
    deadline_ms: int,
    max_retries: int,
    retry_safe: bool,
    backoff_base_ms: float = 25.0,
    clock: Callable[[], float] = time.monotonic,
) -> tuple[T | None, str, list[Attempt]]:
    """Return (value, final_outcome, attempts). final_outcome is succeeded, dependency_timeout,
    or unknown_remote_outcome."""
    deadline_at = clock() + deadline_ms / 1000
    attempts: list[Attempt] = []
    final = "dependency_timeout"
    for index in range(max_retries + 1):
        remaining = deadline_at - clock()
        if remaining <= 0:
            break
        attempts_left = max_retries - index + 1
        per_attempt = remaining / attempts_left
        started = clock()
        try:
            value = await asyncio.wait_for(operation(index), timeout=per_attempt)
        except TimeoutError:
            attempts.append(Attempt(index + 1, "timeout", _ms(started, clock), 0.0))
            final = "dependency_timeout"
            if not retry_safe or index == max_retries:
                break
            backoff = backoff_base_ms * (2**index)
            if clock() + backoff / 1000 >= deadline_at:
                break
            attempts[-1].backoff_ms = backoff
            await asyncio.sleep(backoff / 1000)
            continue
        except UnknownOutcome:
            attempts.append(Attempt(index + 1, "unknown_outcome", _ms(started, clock), 0.0))
            return None, "unknown_remote_outcome", attempts
        attempts.append(Attempt(index + 1, "succeeded", _ms(started, clock), 0.0))
        return value, "succeeded", attempts
    return None, final, attempts


def _ms(started: float, clock: Callable[[], float]) -> float:
    return round((clock() - started) * 1000, 2)
