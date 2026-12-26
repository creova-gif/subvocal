# ADR-002: Day 1 Core Schemas & Portable Export Format

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Day 1 requires core schemas, portable exports, and deterministic contract
tests. The threat model mandates open, portable exports of all customer
records, strict tenant/device isolation, and no unauthorized reuse of
customer data; ADR-001 mandates the core run locally with no external
credentials or proprietary dependencies. The evaluation methodology
requires every measured result tagged `synthetic | laboratory | pilot |
production`.

## Decision
- **`src/schemas.py`**: stdlib-only frozen dataclasses + str enums. No
  pydantic or other third-party runtime deps. Contracts enforced in
  `__post_init__` (non-empty ids, enum types, signal-window bounds,
  unique electrode sites per channel layout, sample-rate/gain bounds,
  confidence bounds, unique metric names).
- **Tenant model**: `Tenant` is the root customer record; `Device`,
  `Wearer`, `CaptureSession`, `Utterance`, `DecodeReport` are
  tenant-scoped via `tenant_id` (`TenantScopedRecord` union).
  `CommandLexicon` is a platform asset (proprietary-resources moat) —
  referenced by key, never exported.
- **Biosignal privacy**: raw EMG frames are never persisted in core
  records. `SignalRef` stores a `signal_hash` (SHA-256 of frame bytes)
  plus window and channel count only; `Wearer` keeps identity in
  `external_ref` (HRIS/clinic MRN) so no PII is expanded in core.
- **Decoder tiers**: `DecoderProfile` records which capability produced
  a `DecodeReport` — `BASELINE_EN_COMMANDS` (OSS) vs
  `MULTILINGUAL_TRANSFER`/`CALIBRATED_USER` (ee/), so reports carry their
  license boundary without importing `ee/`.
- **`src/export.py`**: canonical JSON (sorted keys, tight separators,
  UTF-8). `ExportBundle` = manifest (`format_version`, `schema_version`,
  counts, per-record SHA-256 checksums keyed `Type:id`) + records.
  `export_tenant` is pure (caller supplies `exported_at`), sorts records
  deterministically, excludes platform assets, and raises `SchemaError`
  on cross-tenant records. `ExportBundle.from_bytes` re-verifies stored
  checksums on parse, so tampered or truncated documents are rejected.

## Consequences
- Exports are byte-for-byte reproducible — diffable, attestable, and
  safe to hand to customers for the portability guarantee.
- Adding a tenant-scoped record type means extending
  `TenantScopedRecord`, `Record`, and `_SUB_TYPES`; serialization and
  export pick it up automatically.
- Nested-type coercion is explicit (`_SUB_TYPES`), so schema changes
  must update the hint map; contract tests catch drift.
- Raw-signal capture, preprocessing, and decode execution are out of
  scope for Day 1 and land with the Day 2 engine.
