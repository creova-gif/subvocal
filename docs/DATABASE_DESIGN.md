# Database design — subvocal

PostgreSQL 16. Schema in `db/schema.sql`; ordered migrations in
`db/migrations/NNNN_*.sql` + paired `.down.sql` (ADR-012, 015).
`tests/test_db_schema.py` enforces schema/parity with
`src/schemas.py`.

## Entity map

```
tenants ──┬── devices ───────┐
          ├── wearers ───────┤
          │                  ▼
          │            capture_sessions ──┬── channel_specs  (PK session_id+ordinal)
          │                  │            ├── signal_refs    (PK session_id+ordinal)
          │                  │            ├── utterances
          │                  │            └── decode_reports ── decoder_metrics
          ├── calibration_rounds
          └── audit_events (hash-chained, per-tenant sliceable)

command_lexicons   platform asset — no tenant_id (proprietary moat)
partner_inquiries  intake, no tenant_id (pre-tenant funnel)
schema_migrations  ledger: version, applied_at
```

## Table notes (load-bearing choices)

| Table | Design point |
| --- | --- |
| `tenants` | `slug` unique — human-facing org handle |
| `devices` | `serial` unique globally; indexed per tenant |
| `wearers` | `external_ref` — buyer's own roster key; we don't dictate their ID system |
| `command_lexicons` | `(library_key, version)` unique; `commands` is jsonb — versioned platform assets, immutable per version |
| `capture_sessions` | `status` + `ended_at` (empty string = open — text timestamps rule) |
| `channel_specs` | child table, one row per channel, `ordinal` preserves electrode order; `gain`/`sample_rate_hz` CHECK constraints |
| `signal_refs` | **hash references only** — `signal_hash` + `start/end_ms`; raw EMG never stored (ADR-002) |
| `utterances` | decode output spans; `command` nullable (hypothesis ≠ command) |
| `decode_reports` | `decoder_profile` + `model_version` — reproducibility keys; `result_tag` for eval grouping |
| `decoder_metrics` | PK `(report_id, name)`; `evidence` jsonb — metric provenance |
| `calibration_rounds` | PK `(wearer_id, ordinal)` — the wearer's 5-round set; upsert latest-write-wins, audit chain attests corrections |
| `audit_events` | `seq` PK; `prev_digest`/`digest` chain; `payload` jsonb; tenant-indexed for slice verification |
| `partner_inquiries` | public intake (ADR-017); pre-tenant so no tenant_id |
| `schema_migrations` | version ledger — migration runner refuses drift |

## Conventions

- **Text timestamps.** ISO-8601 as `text` — digests and export
  checksums commit to the wire string; `timestamptz` would
  normalize `Z`→`+00:00` and break byte-exact recomputation.
- **Empty-string sentinels** on open fields (`ended_at`), never
  NULL vs '' ambiguity.
- **CHECK constraints** for domain rules that are cheap and
  permanent (ranges, positivity); richer rules live in
  `schemas.py` validators.
- **Cascade children** (`ON DELETE CASCADE` on session children) —
  a session's channel/signal rows are meaningless alone.
- **Tenant index on every tenant-owned table** — isolation queries
  are the hot path.

## Migration policy (ADR-015)

- Paired up/down files, ledger-tracked, idempotent runner
  (`python3 -m srv.migrate --dsn ...`).
- Down-migrations exist for pre-prod and emergencies;
  customer-visible change follows **expand-contract** (add →
  backfill → switch → drop later).
- Drift re-verified before a down-walk; ledger delete + down SQL in
  one transaction.

## Portability

`src/export.export_tenant` emits a canonical `ExportBundle`
(records + SHA-256 checksums) — a buyer can always leave with
verifiably complete data. Day-1 moat design (ADR-002): portability
is a feature, lock-in is a smell.
