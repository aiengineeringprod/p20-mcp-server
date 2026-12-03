"""Deterministic, deny-by-default authorization. Runs outside the model, at the enforcement point."""

import hashlib

from .contracts import Principal, Role

ROLE_RANK: dict[str, int] = {"reader": 1, "operator": 2}


def role_allows(principal: Principal, required: Role) -> bool:
    return ROLE_RANK.get(principal.role, 0) >= ROLE_RANK[required]


def redact_text(value: str) -> dict[str, int | str]:
    """Audit and telemetry keep a length and a digest of free text, never the text itself."""
    return {"chars": len(value), "sha256": hashlib.sha256(value.encode()).hexdigest()[:16]}
