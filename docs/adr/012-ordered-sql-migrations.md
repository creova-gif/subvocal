# ADR-012: Ordered SQL Migrations — Ledger, Checksums, Fail-Loud Drift

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
Provisioning so far was one monolithic `db/schema.sql` applied
idempotently by `run_pg --init-db`. That works for a fresh database
but can't express a schema *change* on a live one: `IF NOT EXISTS`
silently no-ops on tables whose definition has since evolved. Pilot
deployments need an ordered migration path before the first schema
revision lands, not after.

## Decision
- **`db/migrations/NNNN_name.sql`** — strictly ordered, each applied
  exactly once. `0001_initial_schema.sql` is a verbatim copy of
  `db/schema.sql`; `schema.sql` remains the authoritative
  current-state snapshot that `tests/test_db_schema.py` pins to the
  dataclasses, so a migration's intent is always "the diff toward the
  snapshot."
- **`schema_migrations` ledger** — `(version, name, sha256,
  applied_at)` recorded per migration in the same transaction as its
  DDL, so a failed apply can't leave a ledger entry for a rolled-back
  migration (audit-first consistency with the engine's event model).
- **SHA-256 checksum pins applied files** — re-editing an applied
  migration raises `MigrationError` (drift), same fail-loud posture as
  `Engine.hydrate`: drifted state is never served silently.
- **`srv/migrate.py` is conn-agnostic** — the runner takes a
  psycopg-shaped connection (`cursor()`, `transaction()`), so unit
  tests run on a fake conn and the module stays importable without
  psycopg installed; `import psycopg` happens only in `main()`.
- **`run_pg --init-db`** now applies pending migrations via
  `PostgresStore.migrate()` instead of replaying `schema.sql`;
  **`--seed`** applies `db/seed_demo.sql` as a separate opt-in step.
- **CLI:** `python -m srv.migrate --dsn ...` applies pending;
  `--status` lists applied/pending; `--check` exits nonzero when the
  schema is behind (deploy gate).

## Consequences
- A schema change ships as `0002_x.sql` plus an updated `schema.sql`
  snapshot; `test_db_schema.py` keeps enforcing dataclass parity
  against the snapshot, so migrations and models can't drift apart
  undetected.
- Migrations are not transactional across files by design — each file
  commits independently, so a partial apply is inspectable in the
  ledger and resumable.
- `apply_schema` stays on the store for seed/test use; production
  provisioning goes through `migrate()`.
- No down-migrations (expand-contract is the forward story; rollback
  is a provisioning decision deferred like share-token revocation).
