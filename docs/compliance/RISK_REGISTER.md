# Risk Register — Subvocal ISMS

Scale: Likelihood 1–5, Impact 1–5, Score = L×I.
Bands: 1–6 low · 8–12 medium · 15–25 high.
Seeded from `docs/THREAT_MODEL.md` + the gap sweep. Owner: founder
(solo). First review: on signing POLICIES.md; then quarterly.

| ID | Risk (threat → asset) | L | I | Score | Treatment | Control refs | Residual |
|----|----------------------|---|---|-------|-----------|--------------|----------|
| R-01 | Caller token leaked → admin/operator impersonation | 3 | 4 | 12 | Mitigate | A.8.5, A.5.18: expiry + `POST /v1/auth/revocations` digest denylist | 6 |
| R-02 | Audit chain tampered → evidence worthless | 2 | 5 | 10 | Mitigate | A.5.28: SHA-256 chain, boot re-verify, `verify=full` endpoint | 4 |
| R-03 | Cross-tenant data exposure | 2 | 5 | 10 | Mitigate | A.8.3: tenant pinning, 404-not-403, isolation tests | 3 |
| R-04 | Secret committed to repo → key compromise | 2 | 5 | 10 | Mitigate | A.5.17: env-only, `.env.example` names-only, threat-model test scans for secrets | 4 |
| R-05 | Single node dies → service + evidence offline | 4 | 3 | 12 | Accept (pre-revenue) → mitigate at deploy | A.8.14 (○): runbook DR path documented; HA deferred | 12 |
| R-06 | Public intake flooded → inquiry spam / cost | 3 | 2 | 6 | Mitigate | A.8.6: sliding-window 429 limiter + webhook offload | 4 |
| R-07 | Founder laptop lost → repo+secrets access | 3 | 4 | 12 | Mitigate (partial) | A.7.9/A.8.1 (◐): disk encryption unverified — **action: verify FileVault + rotate minted tokens after loss** | 8 |
| R-08 | Supply-chain dep compromise | 2 | 4 | 8 | Mitigate | A.5.21/A.8.8: locked manifests, dependabot, container rebuild | 6 |
| R-09 | Migration run concurrently → schema corruption | 1 | 4 | 4 | Mitigate | I-3 shipped: `pg_advisory_lock` in `srv/migrate.py` | 2 |
| R-10 | Erasure request mishandled → privacy breach | 3 | 4 | 12 | Mitigate | A.5.34/A.8.10: wearer/inquiry DELETEs + audit trail; retention schedule still draft | 6 |
| R-11 | Tenant exit without export → data trapped claim | 2 | 3 | 6 | Mitigate | A.5.34: `GET /v1/export` self-serve + `DELETE` offboard | 2 |
| R-12 | `src`/`ee` boundary leak → commercial logic exposed | 1 | 4 | 4 | Mitigate | A.5.32: import-boundary test in `test_threat_model.py` | 2 |
| R-13 | Webhook sink dead → silent inquiry loss | 3 | 2 | 6 | Accept | Fire-and-forget by design (ADR-018); `GET /v1/inquiries` polling is the fallback path | 6 |
| R-14 | MemoryStore used in prod → data loss on restart | 2 | 4 | 8 | Mitigate | Docs + runbook steer to `SUBVOCAL_PG_DSN`; revocation durability documented as PG-only | 4 |
| R-15 | Policy never signed → paperwork-only ISMS | 4 | 3 | 12 | Mitigate | POLICIES.md marked DRAFT prominently; SoA holds ◐ until signature — **action: founder signs** | 4 (post-signature) |

## Top-3 right now

1. **R-15** — the ISMS is paperwork until the founder signs POLICIES.md.
   Everything else is downstream of that signature.
2. **R-07** — verify FileVault/disk encryption on the founder laptop;
   it is the only physical asset and carries every secret.
3. **R-01/R-10** — mitigations shipped this cycle (revocations,
   erasure); residual depends on operating the new routes, i.e. on a
   deploy existing.

## Treatment rules

- Score ≥ 15: treat before next release cut.
- 8–12: treat or record explicit acceptance (this register does that).
- Residual risk accepted by: founder. Acceptance recorded here, not
  implied.
