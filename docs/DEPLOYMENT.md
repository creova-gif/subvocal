# Deployment runbook — subvocal

Two processes: the **API** (`srv`, Python stdlib + optional psycopg)
and the **web** tier (Next.js — marketing site, field console at
`/console`, public proof pages, server-side proxies).

## Environment variables

| Var | Tier | Required | Purpose |
| --- | --- | --- | --- |
| `SUBVOCAL_DSN` | api | yes (PG) | Postgres DSN; `--dsn` flag is the equivalent |
| `SUBVOCAL_API_SECRET` | api | for tokens | HMAC secret: license, caller, and share tokens. Deny-by-default where a route needs it |
| `SUBVOCAL_API_AUTH` | api | any non-loopback bind | `required` = every non-public route needs `Authorization: Bearer` (same as `--require-auth`). Public: `GET /healthz`, `GET /v1/share/{token}`, `POST /v1/inquiries` |
| `SUBVOCAL_ALLOW_OPEN` | api | escape hatch | `1` = permit a non-loopback bind (`0.0.0.0`/`::`/empty) with auth off — same as `--allow-open`. Without auth or this flag, an exposed bind exits before serving |
| `SUBVOCAL_API_URL` | web | yes in prod | API base URL the BFF proxies call (default `http://localhost:8321`) |
| `SUBVOCAL_API_TOKEN` | web | with auth | Caller token the proxies inject server-side — never ships to browsers. Mint an `operator` token for the console's tenant |
| `SUBVOCAL_DEMO_LICENSE` | web | for proof mint | License enabling `POST /api/share` → `POST /v1/reports/{id}/share` |
| `SUBVOCAL_INQUIRY_WEBHOOK` | api | optional | URL receiving a JSON POST per `inquiry.received` (ADR-018); without it, poll `GET /v1/inquiries` |
| `SUBVOCAL_TEST_DSN` | tests | for live-PG suite | Enables the live Postgres test classes |
| `PORT` | web | optional | Standalone server port (default 3000) |

Secrets live only in the environment. Caller tokens are verified
offline (HMAC over `kind="caller"` payloads) — nothing to sync.

**Fail-closed bind guard:** both entrypoints refuse a non-loopback
`--host` (`0.0.0.0`, `::`, empty) when auth is off, unless
`--allow-open` / `SUBVOCAL_ALLOW_OPEN=1` is passed deliberately. The
container CMD binds `0.0.0.0`, so a deployment without
`SUBVOCAL_API_AUTH=required` exits at boot rather than serving an
open route table.

## Provision

```bash
# 1. Apply schema — ordered migrations, idempotent
python3 -m srv.run_pg --dsn "$SUBVOCAL_DSN" --init-db --port 8321
#    add --seed to load db/seed_demo.sql (demo tenant/wearer/device/lexicon)

# 2. Mint an operator caller token (console + API clients)
python3 -m srv.mint_caller --actor ops:<name> --role operator \
  --tenant <tenant-id> \
  --issued-at <ISO-8601> --expires-at <ISO-8601> \
  --secret "$SUBVOCAL_API_SECRET"
#    --role admin for platform operators (cross-tenant)

# 3. Mint a share license (enables proof-of-decode minting)
python3 -m srv.mint_license
```

Revoke a live token via `POST /v1/auth/revocations` (admin,
digest-keyed — ADR-018); otherwise mint short-lived tokens and
rotate on expiry.

## Run

```bash
# API — hydrates engine state + re-verifies the audit chain on boot
python3 -m srv.run_pg --dsn "$SUBVOCAL_DSN" --port 8321 \
  --secret "$SUBVOCAL_API_SECRET" --require-auth
#   (boot fails loudly on corrupt state — do not paper over it)

# Web — build once, run the standalone server (`output: standalone`;
# `next start` does NOT serve standalone builds)
cd web && npm ci && npm run build
PORT=3000 SUBVOCAL_API_URL=http://localhost:8321 \
  SUBVOCAL_API_TOKEN=<operator-token> \
  SUBVOCAL_DEMO_LICENSE=<license> \
  node .next/standalone/server.js
```

Health check: `GET /healthz` → `{"ok":true,"audit_head":"…"}`
(unauthenticated — the head doubles as a liveness + chain signal).

## Railway (reference deploy)

One project, three services. `railway.toml` (repo root) targets the
API via the root `Dockerfile`; the web tier uses `web/Dockerfile`.
(Railway deprecated config-as-code in favour of `.railway/railway.ts`
IaC — `railway.toml` still applies on this CLI, or the same settings
can be configured per-service in the dashboard.)

| Service | Source | Env |
| --- | --- | --- |
| Postgres | Railway Postgres plugin | provides `DATABASE_URL` |
| `api` | root `Dockerfile` (`runtime` stage) | `SUBVOCAL_DSN=${{Postgres.DATABASE_URL}}`, `SUBVOCAL_API_SECRET`, `SUBVOCAL_API_AUTH=required`, `PORT` (injected); optional `SUBVOCAL_INQUIRY_WEBHOOK` |
| `web` | `web/Dockerfile`, service root `web/` | `SUBVOCAL_API_URL=http://${{api.RAILWAY_PRIVATE_DOMAIN}}:${{api.PORT}}` (private networking), `SUBVOCAL_API_TOKEN` (operator caller token), `SUBVOCAL_DEMO_LICENSE` (minted license), `PORT` (injected) |

- Migrations run at API boot via `--init-db` in the runtime `CMD` —
  idempotent and advisory-locked, so racing replicas serialize.
- API stays internal (private network); only `web` gets a public
  domain. `SUBVOCAL_API_AUTH=required` + BFF token injection means no
  bearer material reaches browsers.
- Mint `SUBVOCAL_API_TOKEN` (operator, tenant = demo tenant) and
  `SUBVOCAL_DEMO_LICENSE` with `srv.mint_caller` / `srv.mint_license`
  from §Provision, then set them as web service vars.

## Verify post-deploy

```bash
curl -sf https://api.<host>/healthz                              # 200 + audit_head
curl -s -o /dev/null -w '%{http_code}' https://<host>/           # 200
curl -s -o /dev/null -w '%{http_code}' https://<host>/console    # 200
# Auth boundary: no token must 401 (when SUBVOCAL_API_AUTH=required)
curl -s -o /dev/null -w '%{http_code}' https://api.<host>/v1/sessions  # 401
# Public intake stays open
curl -s -X POST https://api.<host>/v1/inquiries \
  -H 'content-type: application/json' \
  -d '{"name":"smoke","organization":"","email":"ops@x.co",
       "interest":"pilot","message":"post-deploy check"}'        # 201
```

Then walk `docs/DEMO.md` end-to-end.

## Rollback

- **Web:** redeploy the previous build — proxies are stateless.
- **API:** restart on the previous image/tag. Boot rehydrates engine
  state and **re-verifies the audit chain**; a chain that fails
  verification stops the boot — investigate, don't bypass.
- **DB:** paired migrations — `python3 -m srv.migrate --dsn "$DSN"
  --down [N]` walks applied versions newest-first (ledger delete +
  down SQL in one transaction, drift re-verified first). Prefer the
  expand-contract playbook in ADR-015 for anything customer-visible;
  `--down` is for pre-prod and emergencies.

## Backup & portability

- Postgres is the system of record — `pg_dump` on a schedule;
  `pg_dump -t audit_events` is the integrity-critical table.
  Reference cadence: nightly full dump + WAL archiving for PITR.
  On Railway, run it from a scheduled job / external cron container:

  ```bash
  # nightly, keep 30
  pg_dump "$SUBVOCAL_DSN" | gzip > "subvocal-$(date -u +%F).dump.gz"
  # integrity-critical slice, separately:
  pg_dump "$SUBVOCAL_DSN" -t audit_events > "audit-$(date -u +%F).sql"
  ```

  Whatever the sink (object storage, off-site copy), test a restore
  quarterly — an untested backup is a hope, not a control.
- Any tenant can self-export canonically: `GET /v1/export` (operator
  pinned to own tenant; admin passes `?tenant=`) wraps
  `src/export.export_tenant` — `ExportBundle` of records + SHA-256
  checksums, usable for DR seed and exit-portability (a Day-1 moat:
  customer data is never trapped). Emits `tenant.exported`.
- Offboarding: `DELETE /v1/tenants/{id}` (admin) removes the tenant
  and all tenant-scoped rows in one transaction — `audit_events` are
  kept by design (chain integrity). `DELETE /v1/wearers/{id}` is
  data-subject erasure; `DELETE /v1/inquiries/{id}` clears intake PII.
- Restore path: `pg_restore`, then boot the API — hydration +
  chain verification is the built-in integrity check.

## Monitoring hooks

- `GET /healthz` for liveness; `audit_head` non-empty implies the
  chain hydrated cleanly.
- `GET /v1/metrics` (admin) — in-process counters: `requests.total`,
  per-method, `responses.{2xx,4xx,5xx}`, `inquiries.received`,
  `sessions.opened`, `sessions.decoded`, `auth.revocations`. Scrape
  every 30–60s with an admin token; alert on `responses.5xx` deltas
  and on `auth.revocations` > 0 (an unexpected revoke is a signal).
- `GET /v1/audit` returns a `verified` flag — a `false` there is a
  page-worthy integrity signal, not a soft error.
- `GET /v1/inquiries` (admin) is the partner funnel — poll it, or set
  `SUBVOCAL_INQUIRY_WEBHOOK` to receive each `inquiry.received` as a
  POST (ADR-018).
- API logs are stdlib stderr — ship to the platform log sink.
