# ADR-008: Restart Durability — Store Read Path & Engine Rehydration

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The store layer was write-through only: the API persisted everything
but booted an empty `Engine`. A restart mid-lifecycle meant open
sessions could no longer accept signal refs or decodes — Postgres
mirrored writes without backing state. A pilot deployment must
survive restarts.

## Decision
- **`Store.load_state() -> StoredState`** — the protocol gains a full
  read: all devices, lexicons, sessions (+channels), signal refs,
  utterances, reports (+metrics), and audit events, with child rows
  ordered by `ordinal` to recover tuple order.
- **`Engine.hydrate(...)`** — loads records verbatim on an empty
  engine. Statuses are trusted from storage, but integrity is not:
  broken references (session→device/lexicon, utterance→session,
  report→session) and status inconsistency (`closed`/`decoded`
  without the corresponding artifacts) raise `SchemaError`; and
  `AuditLog(events)` re-verifies the whole hash chain in its
  constructor. **Corrupt persisted state fails boot loudly — drifted
  state is never served.**
- **`_App` hydrates at construction** — `create_server` over any
  `Store` restarts mid-lifecycle transparently; `MemoryStore` gets
  the same read path for symmetry and wire-level restart tests.

## Consequences
- `srv.run_pg` deployments now survive restarts: hydrated engines
  accept closes/decodes on pre-restart sessions, serve existing
  reports, and continue the audit chain with no re-genesis (verified
  end-to-end against live Postgres).
- Round-trip fidelity is exact — `text` timestamp columns (ADR-006)
  plus ordinals mean a rehydrated record is *equal* to the one
  written, and a forged/gapped chain in the DB fails boot.
