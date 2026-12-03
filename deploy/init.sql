-- P20 schema. Canonical copy: backend/app/schema.sql. deploy/init.sql must stay identical (unit test).
-- Every statement is idempotent so the API can apply it at startup.
CREATE TABLE IF NOT EXISTS cases (
  tenant_id   text        NOT NULL,
  case_id     text        NOT NULL,
  title       text        NOT NULL,
  body        text        NOT NULL,
  status      text        NOT NULL CHECK (status IN ('open', 'closed')),
  priority    text        NOT NULL CHECK (priority IN ('low', 'normal', 'high')),
  resolution  text,
  opened_at   timestamptz NOT NULL DEFAULT now(),
  closed_at   timestamptz,
  PRIMARY KEY (tenant_id, case_id)
);

CREATE TABLE IF NOT EXISTS case_notes (
  id          bigserial   PRIMARY KEY,
  tenant_id   text        NOT NULL,
  case_id     text        NOT NULL,
  caller_id   text        NOT NULL,
  body        text        NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, case_id) REFERENCES cases (tenant_id, case_id)
);
CREATE INDEX IF NOT EXISTS case_notes_case_idx ON case_notes (tenant_id, case_id);

-- Tenant-scoped idempotency: the same key and payload replays the stored result;
-- the same key with a different payload is a conflict.
CREATE TABLE IF NOT EXISTS idempotency_records (
  tenant_id       text        NOT NULL,
  tool            text        NOT NULL,
  idempotency_key text        NOT NULL,
  request_sha256  text        NOT NULL,
  result          jsonb       NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, tool, idempotency_key)
);

-- Audit stores actors, actions and outcomes. It never stores note bodies or secrets.
CREATE TABLE IF NOT EXISTS audit_events (
  id              bigserial   PRIMARY KEY,
  tenant_id       text        NOT NULL,
  caller_id       text        NOT NULL,
  request_id      text        NOT NULL,
  action          text        NOT NULL,
  target          text        NOT NULL,
  outcome         text        NOT NULL,
  policy_version  text        NOT NULL,
  detail          jsonb       NOT NULL DEFAULT '{}'::jsonb,
  created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_tenant_idx ON audit_events (tenant_id, id DESC);
