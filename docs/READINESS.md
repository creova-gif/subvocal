# Engineering & product readiness report — subvocal

As of `main` @ `e5aa434` (2026-12-28). Branch: `main`, remote:
`github.com/creova-gif/subvocal`. All commits pushed.

## Gate A — Product ✅

Core loop works end-to-end on real infrastructure, no mock paths:

- open → close → decode → share → public proof, driven live against
  Postgres with caller auth on (verified 2026-12-28: session
  `sess_9e2c5e72b73bcc13` decoded, report shared, `/proof/<token>`
  rendered).
- Org provisioning, existence enforcement, and tenant isolation
  enforced on both backends (ADR-013/014); the last MemoryStore/PG
  divergence (device enrollment) is closed.
- Pilot funnel is live: `/pilot` → `/api/pilot` → public
  `POST /v1/inquiries` → persisted `PartnerInquiry` + no-PII
  `inquiry.received` audit event.

## Gate B — Design ✅

- `DESIGN.md` records the Paper-kit world: light bone marketing
  palette + night console palette, token system in `globals.css`.
- Pages verified by desktop (1440×900) and mobile (390×844)
  screenshots: `/`, `/product`, `/docs`, `/pilot`, `/privacy`,
  `/terms`, `/console` — no layout defects found.
- Authored hero graphic (`BurstTrace` SVG), no stock templates,
  no dead controls: every button on the site is a link or a working
  form; the console drives real API calls.

## Gate C — Engineering ✅

- 192 tests + 69 subtests green; ruff and mypy clean; `tsc --noEmit`
  and `next build` clean (20 routes).
- CI (`ci.yml`): lint, typecheck, full suite on a postgres:16
  service, benchmark/eval reproducibility gate, container build,
  web typecheck/build/fixture-diff.
- Auth: HMAC caller tokens (admin/operator), deny-by-default;
  public surface is `/healthz`, `GET /v1/share/{token}`,
  `POST /v1/inquiries` (rate-limited 8/10min per IP).
- No raw biosignal ever leaves the client — `SignalRef` SHA-256
  hashing is client-side (`web/lib/capture.ts`).

## Gate D — Operations ✅ (docs) / external (infra)

- `docs/DEPLOYMENT.md`: env matrix, provision, run (incl. the
  `output: standalone` server caveat), post-deploy verification,
  rollback (`migrate --down` + chain reverify), backup/restore,
  monitoring hooks.
- Durability by construction: ordered migrations with drift-checked
  ledger + paired down files; boot-time hydrate + full audit-chain
  re-verification (fail-loud, not repair).
- External blockers: no authorized deploy target yet, no hosted
  monitoring/error-reporting sink, no backup schedule running on
  real infra — procedures are documented, infra is not provisioned.

## Gate E — Commercial ✅ (surface) / external (traction)

- Marketing site live in-repo: `/` `/product` `/docs` `/pilot`
  `/privacy` `/terms` sitemap/robots; console at `/console`.
- `docs/DEMO.md` repeatable walkthrough; `docs/READINESS.md` (this
  file); `PRODUCT.md` product truth.
- Claims discipline: reports carry `result_tag`
  (`synthetic|laboratory|pilot|production`); no invented
  testimonials, metrics, or certifications anywhere on the site.
- External blocker: the M3 promotion gate itself — a design-partner
  pilot + held-out real eval — requires real wearers on a real
  floor. Everything needed to *run* that pilot (provisioning, auth,
  audit proof, intake funnel) now exists.

## Known limitations / deferred work

- **Token revocation:** resolved — digest denylist via
  `POST /v1/auth/revocations` (ADR-018); still rotate on expiry.
- **Inquiry notifications:** resolved — `SUBVOCAL_INQUIRY_WEBHOOK`
  sink POSTs each `inquiry.received` (ADR-018); admin poll remains
  the fallback.
- **Migration locking:** resolved — `pg_advisory_lock` wraps apply
  and rollback (ADR-012/015).
- **Scopes:** two roles (admin/operator); no per-route permissions
  (ADR-014).
- **Tenant self-serve:** tenants/wearers provision via admin or
  seed; there is no partner-facing signup flow (deliberate — pilots
  are provisioned, not self-registered).

## Test evidence

`pytest tests/`: 200 passed, 3 skipped (live-PG-gated without DSN),
69 subtests. `ruff check`: clean. `mypy src benchmarks evals ee srv`:
28 files clean. `next build`: 20 routes, 103 kB first load.
Live-PG smoke (2026-12-28): provision → open → close → decode →
share → `/v1/audit` `verified:true` → inquiry intake 201.
