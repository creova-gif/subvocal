# ADR-015: Down Migrations and the Expand-Contract Playbook

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
ADR-012 made schema change ordered and checksummed, but forward-only:
once a migration applied, the ledger could never unwind it. A bad
migration on a pilot deployment meant manual surgery — precisely the
drift the ledger exists to prevent. Rollback needs to be as
transactional and fail-loud as apply.

## Decision
- **`NNNN_name.down.sql`** ships alongside each migration. Down files
  are paired by full stem (`0002_x.down.sql` ↔ `0002_x.sql`) —
  orphans and name mismatches are `MigrationError`s, never silently
  ignored.
- **`srv.migrate.rollback(conn, dir, steps)`** walks the *applied*
  ledger newest-first. Per migration, inside one transaction: delete
  the ledger row, then run the down SQL. Order matters — a down file
  may drop `schema_migrations` itself (full teardown), so the delete
  must land first. If anything fails, the pair rolls back together
  and the ledger stays truthful.
- **Drift is re-checked before rollback.** `rollback` verifies every
  applied checksum against on-disk content first — a tampered file
  fails loud before any down SQL runs, same posture as `pending()`.
- **Missing down file = hard error.** The runner never guesses an
  inverse; a migration that can't ship a tested down file is a
  migration that can't roll back, and we say so.
- **CLI:** `python -m srv.migrate --dsn ... --down [N]` (default 1).
  `PostgresStore.rollback(steps)` mirrors `PostgresStore.migrate`.
- `db/migrations/0001_initial_schema.down.sql` is the full teardown —
  children first by FK order, `schema_migrations` last.

## Playbook — how schema change lands
1. **Expand.** New migration adds-only: new tables, new nullable or
   defaulted columns, new indexes (`CONCURRENTLY` if a deployment is
   live). Old code keeps working; `schema.sql` snapshot is updated to
   the new current state in the same PR.
2. **Backfill/migrate.** A separate migration (or application pass)
   populates new structures. Data migrations get down files that
   *restore* — if that's impossible, the PR argues why in the ADR
   trail and the migration ships without one (rollback stops there).
3. **Contract.** Only after every deployment runs the expanded code
   does a later migration drop the old shape. Contract migrations
   are where `--down` matters most: the down file restores the
   dropped shape.
4. **Every down file is exercised** — the migration tests round-trip
   apply → rollback → re-apply on the fake conn, and the live-PG
   suite does the same against real Postgres.

## Consequences
- `run_pg --init-db` stays apply-only — rollbacks are deliberate
  operator actions via the migrate CLI, never automatic.
- The ledger remains append-mostly: rows leave only through
  `rollback`, inside the same transaction as the inverse DDL.
- **Deferred:** branch/linear-history enforcement beyond version
  ordering, migration dry-run/`--plan` output, and locking
  (`pg_advisory_lock`) for concurrent deploys — pilots run
  single-writer.
