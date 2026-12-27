# ADR-007: Service Layer — stdlib API, Store Port, Postgres Path

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
M2→M3 requires wiring capture ingest into the engine: an API plus
Postgres persistence. ADR-001 keeps the core stdlib-only and ADR-003
keeps the engine pure/in-memory — so the service surface must be
additive, not invasive, and persistence must be a boundary the engine
never sees.

## Decision
- **`srv/`** — a new package at the level of `ee/` (outside `src/`
  core), containing the service layer.
- **`srv/api.py`** — stdlib `http.server` JSON API. The engine stays
  pure: handlers parse wire documents, call engine methods with
  caller-supplied timestamps (`X-Actor` header for attribution), and
  write results through a `Store`. Routes:
  - `POST /v1/devices` — `{record, at}` envelope.
  - `POST /v1/lexicons` — platform assets (no tenant).
  - `POST /v1/sessions` — open a capture session; engine `stable_id`
    derives ids.
  - `POST /v1/sessions/{id}/close` — attach signal hashes + end time.
  - `POST /v1/sessions/{id}/decode` — commit `DecodeHypothesis`es;
    returns the `DecodeReport` (201).
  - `GET /v1/sessions[/{id}]`, `GET /v1/reports/{id}`, `GET /healthz`.
  - Engine lifecycle violations map to 409, parse/schema failures to
    400, unknown ids to 404.
  - `MemoryStore` default → `python -m srv.api` runs the full product
    loop with zero third-party packages.
- **`srv/store.py`** — the write-through `Store` port:
  `put_device/put_lexicon/put_session/put_signal_refs/put_utterances/
  put_report/append_audit` + `load_state()`. Org rows
  (tenants/wearers) are deliberately excluded: the engine only sees
  their ids, and in Postgres they are seeded provisioning data
  (`db/seed_demo.sql`) — FK enforcement is the database's job.
- **`srv/pgstore.py` + `srv/run_pg.py`** — psycopg-backed store.
  `psycopg` imports at `pgstore` top level and is only reachable via
  `run_pg` (`python -m srv.run_pg --dsn ... [--init-db]`), keeping
  `srv.api` importable with zero deps.
- **Audit write-through** — after each engine call the API slices new
  `AuditEvent`s and persists them; the same hash chain that exists in
  memory lands in `audit_events` (`seq`, `prev_digest`, `digest`).
  Audit writes precede entity writes so a failed transition still
  lands in the persisted chain, keeping it contiguous and
  `AuditLog`-verifiable end-to-end.

## Consequences
- The full product loop now runs over HTTP: device → lexicon →
  session → close → decode → report.
- `tests/test_api.py` exercises the real wire (threaded server +
  urllib); `tests/test_pgstore.py` pins SQL shape via a recording
  fake connection, gated on the optional `psycopg` driver.
- `tests/test_pg_integration.py` runs the same flow against a live
  postgres:16 (CI service container on push) gated on
  `SUBVOCAL_TEST_DSN`. It verified two corrections the fake could not
  catch:
  - `executemany` is a **Cursor** method in psycopg3 — store ops use
    `with conn.cursor()`.
  - **Timestamps are `text` columns** (ADR-006) — `timestamptz`
    normalization would silently corrupt audit digests.
