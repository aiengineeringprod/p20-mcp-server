import json
import os
from dataclasses import dataclass, field

from .contracts import Principal

SERVER_NAME = "p20-governed-mcp"
SERVER_VERSION = "1.0.0"
POLICY_VERSION = "2026-12-01.1"


@dataclass(frozen=True)
class Settings:
    """Runtime configuration. Secrets come from the environment, never from source."""

    database_url: str
    auth_keys: dict[str, Principal] = field(default_factory=dict)
    tool_deadline_ceiling_ms: int = 2000
    tool_max_retries_ceiling: int = 2
    max_concurrent_tool_calls: int = 16

    @classmethod
    def from_env(cls) -> "Settings":
        keys = json.loads(os.environ["AUTH_KEYS"])
        if not isinstance(keys, dict) or not keys:
            raise ValueError("AUTH_KEYS must be a non-empty object")
        if any(len(key) < 32 or key.startswith("replace-") for key in keys):
            raise ValueError("Every API key must be random and at least 32 characters")
        return cls(
            database_url=os.environ["DATABASE_URL"],
            auth_keys={key: Principal.model_validate(value) for key, value in keys.items()},
        )
