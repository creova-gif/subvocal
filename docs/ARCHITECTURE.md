# Architecture — subvocal

Two deployable processes plus a database. One engine, one wire
contract, one audit trail.

```
                     ┌─────────────┐
   browser ─────────▶│  web (Next) │──┐ BFF proxies inject
                     │  :3000      │  │ SUBVOCAL_API_TOKEN
                     └─────────────┘  │ server-side
                                      ▼
                     ┌─────────────────────────┐      ┌──────────────┐
   API clients ─────▶│  api (srv, stdlib http) │─────▶│  PostgreSQL  │
   Bearer tokens     │  :8321                  │      │  13 tables   │
                     └──────────┬──────────────┘      └──────────────┘
                                │ in-process
                     ┌──────────▼──────────────┐
                     │  engine (src) — pure    │
                     │  sessions, decode,      │
                     │  audit chain, export    │
                     └─────────────────────────┘
```

## Boundaries

- **`src/` — the engine.** Pure domain logic: wire schemas
  (`schemas.py`), the session/decode state machine (`engine.py`),
  the hash-chained audit trail (`audit.py`), canonical export
  (`export.py`). No I/O, no HTTP, no DB. Everything it emits is
  deterministic — benchmarks and evals reproduce reports
  byte-for-byte (ADR-004).
- **`srv/` — the service layer.** Stdlib `http.server` API
  (`api.py`) with zero third-party deps on the memory path;
  `pgstore.py` adds the Postgres adapter (psycopg, optional).
  `auth.py` verifies HMAC caller tokens; `share.py` mints/verifies
  share tokens; `run_pg.py` is the production entrypoint;
  `mint_caller.py`/`mint_license.py` are the offline token tools
  (ADRs 007, 014).
- **`ee/` — the licensed boundary.** Calibration rounds, language
  packs, training hooks gated by offline license tokens
  (`license.py`, `license_check.py`). `ee/` never leaks into `src/`
  (ADR-005, THREAT_MODEL).
- **`web/` — the product surface.** Next.js App Router with
  `output: standalone`. Marketing pages are static; `/console` and
  `/proof/[token]` go through route handlers in `app/api/` that
  call the API server-side — the caller token never reaches a
  browser (ADR-011).
- **`db/` — the schema.** Ordered paired migrations
  (`migrations/NNNN_*.sql` + `.down.sql`) applied by `srv.migrate`;
  `schema.sql`/`seed_demo.sql` mirror them (ADR-012, 015).

## Data flow — the product loop

```
POST /v1/sessions            open capture session (tenant-scoped)
POST /v1/sessions/{id}/close attach signal_refs (hash refs, not raw EMG)
POST /v1/sessions/{id}/decode decode via lexicon → DecodeReport
POST /v1/reports/{id}/share  license-gated → share token
GET  /proof/{token}          public redacted report + attestation card
```

Every mutation appends an `audit_events` row whose digest chains to
the previous head. Boot rehydrates state **and re-verifies the
chain** — a corrupt chain fails the boot loudly (ADR-008).

## Key invariants

1. **Raw biosignal is never stored.** `signal_refs` carry
   `signal_hash` + window bounds; the payload_hash rule is the
   threat-model boundary for EMG (ADR-002).
2. **Rejected, not guessed.** Decode returns hypotheses with
   confidence; below threshold it rejects rather than fabricating.
3. **Tenant isolation is enforced in the engine**
   (`open_session`), not just in route handlers — cross-tenant
   device/wearer mixes are rejected below the API layer.
4. **Determinism is a contract.** Given identical wire docs and
   timestamps, the engine emits identical reports — that's what
   makes proof-of-decode independently recomputable.
5. **Text timestamps.** ISO-8601 stored as `text` so digests and
   export checksums commit to the wire string byte-exact.

## Evolution paths

- **Scale:** the API is stateless per request — store is the only
  shared state. Horizontal API replicas front one PG. No queue is
  needed at pilot scale; decode is sub-second on the lexicon path.
- **Real decode models:** the `decoder_profile` seam isolates the
  lexicon baseline from future model-backed decoders; reports
  already carry `model_version`.
- **ee growth:** new licensed features land behind
  `require_feature` without touching `src/`.

## Decision register

Architecture decisions live in `docs/adr/` — 001 (core), 002
(schemas/export), 003 (audit), 006 (PG layout), 007 (stdlib API),
008 (rehydration), 009 (share pages), 011 (web contract), 012
(migrations), 014 (auth), 016 (partner-verifiable audit), 017
(inquiries). `docs/SYSTEM_DESIGN.md` covers the reasoning style;
each ADR carries alternatives + consequences.
