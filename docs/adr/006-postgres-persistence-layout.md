# ADR-006: PostgreSQL Persistence Layout

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The M2→M3 track (pilot-readiness) needs a durable store for tenant
data — the in-memory core (ADR-003) survives a process but not a
restart. ADR-001 fixes the stack: stdlib-only Python core, so the
schema contract lives in exactly two places (`src/schemas.py` and
SQL DDL) and must be pinned mechanically.

## Decision
- **`db/schema.sql`** — PostgreSQL 16 DDL mirroring every record type
  in `src/schemas.py` plus the `src/audit.py` chain. Conventions:
  - One table per record; child collections (`channels`,
    `signal_refs`, `utterances`, `metrics`) are separate tables with
    `ordinal` preserving tuple order.
  - `SignalWindow` fields flatten to `window_start_ms`/`window_end_ms`
    column pairs.
  - `tenant_id` is a real FK column on every tenant-scoped table with
    a `<table>_tenant_idx` index; `command_lexicons` deliberately has
    no `tenant_id` — the command library is platform IP (ADR-002).
  - **Timestamps are `text` columns, not `timestamptz`** — Postgres
    normalizes `"...Z"` to `"+00:00"` on read, which silently corrupts
    audit digests and export checksums that commit to the wire string.
    ISO-8601 text round-trips byte-exact and still sorts correctly.
  - `audit_events` stores `seq`, `prev_digest`, `digest` so the hash
    chain survives persistence unchanged.
  - `ON DELETE CASCADE` on child rows keeps tenant teardown to one
    statement; `CREATE TABLE IF NOT EXISTS` keeps application
    rerunnable (apply-once DDL, not a migration system).
  - `signal_refs` stores only `signal_hash` — raw biosignal never
    persists (THREAT_MODEL).
- **`db/seed_demo.sql`** — demo tenant/wearer provisioning rows. Org
  data is provisioning input, not engine output.
- **Parity is enforced** by `tests/test_db_schema.py`: dataclass
  fields are diffed against parsed DDL columns (with explicit
  child-table/`SignalWindow`/rename exceptions), orphan tables are
  rejected, and the tenant-index + no-tenant-on-lexicons invariants
  are asserted.

## Consequences
- Schema changes have two surfaces to keep in sync
  (`src/schemas.py`, `db/schema.sql`); the parity test makes the sync
  obligation executable rather than documented.
- `db/schema.sql` is apply-once DDL, not a migration system —
  `CREATE TABLE IF NOT EXISTS` does not alter existing tables; dev
  volumes are recreated on DDL changes. Real migrations land with
  provisioning.
