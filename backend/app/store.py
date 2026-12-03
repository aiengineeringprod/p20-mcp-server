"""Durable state: cases, notes, idempotency records and audit events.

Every query is scoped by tenant_id taken from the authenticated principal, never from tool input.
"""

import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

SCHEMA_PATH = Path(__file__).parent / "schema.sql"
FIXTURES_PATH = Path(__file__).parent.parent / "fixtures" / "cases.json"

MutationResult = tuple[str, dict[str, Any]]


class Store:
    def __init__(self, database_url: str, policy_version: str):
        self.policy_version = policy_version
        self.engine: AsyncEngine = create_async_engine(database_url, pool_pre_ping=True)

    async def initialize(self) -> None:
        statements = [s.strip() for s in SCHEMA_PATH.read_text().split(";") if s.strip()]
        async with self.engine.begin() as conn:
            for statement in statements:
                # Strip leading comment lines so each chunk is a single executable statement.
                body = "\n".join(
                    line for line in statement.splitlines() if not line.lstrip().startswith("--")
                ).strip()
                if body:
                    await conn.execute(text(body))

    async def seed(self) -> None:
        """Insert fixture cases. Re-running is a no-op (ON CONFLICT DO NOTHING)."""
        fixtures = json.loads(FIXTURES_PATH.read_text())["tenants"]
        async with self.engine.begin() as conn:
            for tenant_id, cases in fixtures.items():
                for case in cases:
                    await conn.execute(
                        text(
                            """INSERT INTO cases (tenant_id, case_id, title, body, status, priority,
                                 resolution, closed_at)
                               VALUES (:tenant, :case_id, :title, :body, :status, :priority,
                                 :resolution, CASE WHEN :status = 'closed' THEN now() END)
                               ON CONFLICT (tenant_id, case_id) DO NOTHING"""
                        ),
                        {
                            "tenant": tenant_id,
                            "case_id": case["case_id"],
                            "title": case["title"],
                            "body": case["body"],
                            "status": case["status"],
                            "priority": case["priority"],
                            "resolution": case.get("resolution"),
                        },
                    )

    async def ready(self) -> None:
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    async def close(self) -> None:
        await self.engine.dispose()

    async def list_cases(
        self, tenant_id: str, *, status: str | None, query: str | None, limit: int
    ) -> list[dict[str, Any]]:
        clauses = ["c.tenant_id = :tenant"]
        params: dict[str, Any] = {"tenant": tenant_id, "limit": limit}
        if status in ("open", "closed"):
            clauses.append("c.status = :status")
            params["status"] = status
        if query:
            clauses.append("(c.title ILIKE :q ESCAPE '\\' OR c.body ILIKE :q ESCAPE '\\')")
            # Escape LIKE wildcards so user input is matched literally.
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            params["q"] = f"%{escaped}%"
        sql = f"""SELECT c.case_id, c.title, c.status, c.priority, c.opened_at,
                         (SELECT count(*) FROM case_notes n
                           WHERE n.tenant_id = c.tenant_id AND n.case_id = c.case_id) AS note_count
                  FROM cases c WHERE {" AND ".join(clauses)}
                  ORDER BY c.case_id LIMIT :limit"""
        async with self.engine.connect() as conn:
            rows = (await conn.execute(text(sql), params)).mappings().all()
        return [dict(row) for row in rows]

    async def get_case(self, tenant_id: str, case_id: str) -> dict[str, Any] | None:
        async with self.engine.connect() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """SELECT case_id, title, body, status, priority, resolution, opened_at, closed_at
                           FROM cases WHERE tenant_id = :tenant AND case_id = :case_id"""
                        ),
                        {"tenant": tenant_id, "case_id": case_id},
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            notes = (
                (
                    await conn.execute(
                        text(
                            """SELECT id, caller_id, body, created_at FROM case_notes
                           WHERE tenant_id = :tenant AND case_id = :case_id ORDER BY id"""
                        ),
                        {"tenant": tenant_id, "case_id": case_id},
                    )
                )
                .mappings()
                .all()
            )
        return {**dict(row), "notes": [dict(note) for note in notes]}

    async def run_idempotent(
        self,
        tenant_id: str,
        tool: str,
        key: str,
        request_sha256: str,
        mutate: Callable[[Any], Awaitable[MutationResult]],
    ) -> tuple[str, dict[str, Any]]:
        """Run a mutation at most once per (tenant, tool, key).

        Returns ("created", result), ("replayed", stored_result) or ("conflict", {}).
        A transaction-scoped advisory lock serialises concurrent requests with the same key.
        Only successful mutations are stored, so a refused request can be retried.
        """
        async with self.engine.begin() as conn:
            await conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:k))"),
                {"k": f"{tenant_id}:{tool}:{key}"},
            )
            row = (
                (
                    await conn.execute(
                        text(
                            """SELECT request_sha256, result FROM idempotency_records
                           WHERE tenant_id = :tenant AND tool = :tool AND idempotency_key = :key"""
                        ),
                        {"tenant": tenant_id, "tool": tool, "key": key},
                    )
                )
                .mappings()
                .first()
            )
            if row is not None:
                if row["request_sha256"] != request_sha256:
                    return "conflict", {}
                return "replayed", dict(row["result"])
            status, result = await mutate(conn)
            if status == "created":
                await conn.execute(
                    text(
                        """INSERT INTO idempotency_records
                             (tenant_id, tool, idempotency_key, request_sha256, result)
                           VALUES (:tenant, :tool, :key, :sha, CAST(:result AS jsonb))"""
                    ),
                    {
                        "tenant": tenant_id,
                        "tool": tool,
                        "key": key,
                        "sha": request_sha256,
                        "result": json.dumps(result),
                    },
                )
            return status, result

    @staticmethod
    def add_note_mutation(tenant_id: str, caller_id: str, case_id: str, body: str):
        """Build the transactional mutation for run_idempotent (adds one note to a case)."""

        async def mutate(conn) -> MutationResult:
            exists = (
                await conn.execute(
                    text("SELECT 1 FROM cases WHERE tenant_id = :t AND case_id = :c"),
                    {"t": tenant_id, "c": case_id},
                )
            ).first()
            if exists is None:
                return "not_found", {}
            row = (
                (
                    await conn.execute(
                        text(
                            """INSERT INTO case_notes (tenant_id, case_id, caller_id, body)
                           VALUES (:t, :c, :caller, :body) RETURNING id, created_at"""
                        ),
                        {"t": tenant_id, "c": case_id, "caller": caller_id, "body": body},
                    )
                )
                .mappings()
                .one()
            )
            return "created", {
                "case_id": case_id,
                "note_id": row["id"],
                "created_at": row["created_at"].isoformat(),
            }

        return mutate

    @staticmethod
    def close_case_mutation(tenant_id: str, case_id: str, reason: str):
        """Build the transactional mutation that moves a case from open to closed."""

        async def mutate(conn) -> MutationResult:
            row = (
                (
                    await conn.execute(
                        text(
                            "SELECT status FROM cases WHERE tenant_id = :t AND case_id = :c FOR UPDATE"
                        ),
                        {"t": tenant_id, "c": case_id},
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                return "not_found", {}
            if row["status"] != "open":
                return "invalid_state", {"status": row["status"]}
            await conn.execute(
                text(
                    """UPDATE cases SET status = 'closed', resolution = :r, closed_at = now()
                       WHERE tenant_id = :t AND case_id = :c"""
                ),
                {"r": reason, "t": tenant_id, "c": case_id},
            )
            return "created", {"case_id": case_id, "status": "closed"}

        return mutate

    async def record_audit(
        self,
        *,
        tenant_id: str,
        caller_id: str,
        request_id: str,
        action: str,
        target: str,
        outcome: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    """INSERT INTO audit_events
                         (tenant_id, caller_id, request_id, action, target, outcome, policy_version, detail)
                       VALUES (:tenant, :caller, :rid, :action, :target, :outcome, :policy,
                               CAST(:detail AS jsonb))"""
                ),
                {
                    "tenant": tenant_id,
                    "caller": caller_id,
                    "rid": request_id,
                    "action": action,
                    "target": target,
                    "outcome": outcome,
                    "policy": self.policy_version,
                    "detail": json.dumps(detail or {}),
                },
            )

    async def list_audit(self, tenant_id: str, limit: int) -> list[dict[str, Any]]:
        async with self.engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT id, caller_id, request_id, action, target, outcome, policy_version,
                                  detail, created_at
                           FROM audit_events WHERE tenant_id = :t ORDER BY id DESC LIMIT :l"""
                        ),
                        {"t": tenant_id, "l": limit},
                    )
                )
                .mappings()
                .all()
            )
        return [dict(row) for row in rows]
