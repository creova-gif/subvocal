# TASKS.md — Subvocal — Ultra-Low-Power Silent-Speech EMG Wearable Interface

- [x] Scaffold full governance, moat pack, labs, `src/`, `tests/`, and `.docx` spec
- [x] Day 1: Core schemas, portable exports, and baseline tests
- [x] Day 2: Primary engine & audit trail
- [x] Day 3: Frontier core & reproducible `benchmarks/` + `evals/`
- [x] Day 4: Commercial `/ee` boundary & `docs/THREAT_MODEL.md` controls
- [x] Day 5: End-to-end verification & promote moat register `M1 -> M2`
- [ ] M2 -> M3 pilot-readiness track:
  - [x] PostgreSQL persistence layout (`db/schema.sql` + `db/seed_demo.sql`, DDL↔dataclass parity contract) — ADR-006
  - [x] Service layer: `srv/` stdlib API + `Store` port + `MemoryStore`/`PostgresStore` + `run_pg` entrypoint — ADR-007
  - [x] Restart durability: `Store.load_state()` + `Engine.hydrate()` rehydration with integrity + chain verification — ADR-008
  - [x] Live-Postgres integration test (`SUBVOCAL_TEST_DSN` gate, CI postgres:16 service) — caught seed-ordering and session-id collision issues the fake could not
  - [x] License-gated public proof-of-decode pages — `srv/share.py` HMAC tokens, `POST /v1/reports/{id}/share` + public `GET /v1/share/{token}`, `srv/mint_license.py` vendor CLI — ADR-009
  - [x] Outcome-calibration pipeline — `calibration_rounds` table, `Store.put/list_calibration_rounds`, license-gated `POST /v1/calibration/rounds` + `GET /v1/calibration` — ADR-010
  - [x] Field console — `web/` Next.js 15 app (ops console + public `/proof/[token]` page), BFF API proxies (license + actor server-side), `lib/capture.ts` client-side SHA-256 SignalRef hashing, `lib/schema.ts` TS mirror pinned by `tests/test_web_contract.py` — ADR-011
  - [x] Ordered SQL migrations — `db/migrations/NNNN_name.sql` + `schema_migrations` ledger (SHA-256 drift detection), `srv/migrate.py` conn-agnostic runner + `--status`/`--check` CLI, `run_pg --init-db`/`--seed` rewired — ADR-012
  - [x] Org provisioning — `put/get/list_{tenant,wearer}` on the Store port (both backends), `POST`/`GET /v1/tenants` + `/v1/wearers` (idempotent, audited `*.provisioned` events), `open_session` 404s unknown org rows on MemoryStore *and* PG, console selects populated from the API — ADR-013
  - [x] Caller auth — `srv/auth.py` tenant-scoped bearer tokens (admin/operator roles, `kind`-separated HMAC format), `SUBVOCAL_API_AUTH=required` gate, token-derived audit actor, list filtering + cross-tenant 404 posture, device↔tenant existence check, `srv/mint_caller` CLI, BFF `SUBVOCAL_API_TOKEN` injection — ADR-014
  - [x] Down migrations — `NNNN_name.down.sql` companions paired by stem, `srv.migrate.rollback()` (newest-first, ledger-delete + down SQL in one transaction, drift re-checked, missing down = hard error), `--down [N]` CLI, `PostgresStore.rollback`, expand-contract playbook — ADR-015
