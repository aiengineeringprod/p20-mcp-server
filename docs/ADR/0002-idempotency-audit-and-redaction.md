# ADR 0002: Idempotency fingerprints and content-free audit

**Status:** accepted for this slice.

**Decision.** Side-effect tools require an `idempotency_key`. The stored record keeps a SHA-256
fingerprint of the normalised payload. Audit events store actor, action, target, outcome and policy
version, and never store note bodies or keys.

**Why.** Retries are common after a timeout. Replays must not write twice, and a reused key with new
content must not silently succeed. Auditors need outcomes, not content, so the audit table stays
low-risk if it leaks.

**Consequences.** The audit write runs after the mutation and is not atomic with it. If it fails, the
caller gets `internal` with a note that the outcome is not recorded. This is a known gap, listed in the README.
