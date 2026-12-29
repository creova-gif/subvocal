# Operations — subvocal

Day-2 runbook. Provisioning and rollback live in
`docs/DEPLOYMENT.md`; this is the operating picture.

## Processes

| Process | Command | Port |
| --- | --- | --- |
| API | `python3 -m srv.run_pg --dsn "$SUBVOCAL_DSN" --port 8321 --secret "$SUBVOCAL_API_SECRET" --require-auth` | 8321 |
| Web | `node .next/standalone/server.js` (env: `PORT`, `SUBVOCAL_API_URL`, `SUBVOCAL_API_TOKEN`, `SUBVOCAL_DEMO_LICENSE`) | 3000 |
| Memory API (dev) | `python3 -m srv.api --port 8322 --secret ...` | 8322 |

## Health & integrity signals

| Signal | Where | Healthy |
| --- | --- | --- |
| Liveness | `GET /healthz` | `{"ok": true, "audit_head": "<digest>"}` — head non-empty means chain hydrated cleanly |
| Integrity | `GET /v1/audit` | `verified: true` per tenant — `false` is page-worthy, not a soft error |
| Partner funnel | `GET /v1/inquiries` (admin) or `SUBVOCAL_INQUIRY_WEBHOOK` sink | webhook fires per inquiry; poll is the fallback |
| Counters | `GET /v1/metrics` (admin) | `requests.*`, `responses.*xx`, `inquiries.received`, `sessions.opened`, `sessions.decoded`, `auth.revocations` — scrape target for the sink; in-process, resets on restart |
| Logs | stderr on both processes | ship to the platform sink (blocked: no sink provisioned) |

## Token lifecycle

```bash
# operator (per tenant, console + clients)
python3 -m srv.mint_caller --actor ops:<name> --role operator \
  --tenant <tenant-id> --issued-at <iso> --expires-at <iso> \
  --secret "$SUBVOCAL_API_SECRET"

# admin (platform, cross-tenant)
python3 -m srv.mint_caller --actor ops:<name> --role admin \
  --issued-at <iso> --expires-at <iso> --secret "$SUBVOCAL_API_SECRET"

# license (enables share-mint + ee surfaces)
python3 -m srv.mint_license
```

Revoke on suspicion, rotate on expiry (ADR-018):

```bash
curl -X POST http://<api>:8321/v1/auth/revocations \
  -H "authorization: Bearer <admin-token>" \
  -H 'content-type: application/json' \
  -d '{"token": "<the-token>", "reason": "device lost"}'
```

Revocation is digest-keyed — `GET /v1/auth/revocations` lists
digests + actors, never token material. Web's
`SUBVOCAL_API_TOKEN` should be an operator token for the console
tenant; `SUBVOCAL_DEMO_LICENSE` enables the demo share-mint.

## Inquiry notifications (ADR-018)

Set `SUBVOCAL_INQUIRY_WEBHOOK` on the API — on `inquiry.received`
the server POSTs the inquiry doc to that URL on a daemon thread.
Fire-and-forget: a dead sink logs to stderr, never blocks the 201.
Without it, admin polls `GET /v1/inquiries`.

## Boot semantics

`run_pg` applies nothing destructive: hydration loads tables into
engine state and re-verifies the audit chain. **A failed
verification stops the boot.** Treat as integrity incident:
inspect `audit_events` around the reported seq, restore from
backup if needed, never bypass the check to "get it up."

## Backup & DR

- `pg_dump` on schedule; `-t audit_events` is integrity-critical
  (the chain is the product's evidence).
- Tenant-level canonical export: `src.export.export_tenant` —
  records + SHA-256 checksums; doubles as DR seed and
  exit-portability.
- Restore: `pg_restore` → boot API → hydration + chain verify is
  the integrity check.

## Migrations

```bash
python3 -m srv.migrate --dsn "$SUBVOCAL_DSN"            # apply pending
python3 -m srv.migrate --dsn "$SUBVOCAL_DSN" --down N    # walk back N (pre-prod/emergency)
```

`apply_pending`/`rollback` hold a session-level `pg_advisory_lock`
so concurrent runners serialize safely. Expand-contract for
customer-visible change (ADR-015).

## Incident cues

| Symptom | First move |
| --- | --- |
| API 401s everything | `SUBVOCAL_API_AUTH` set without valid minted tokens — check `SUBVOCAL_API_SECRET` matches minting env |
| Boot fails on chain verify | integrity incident — inspect `audit_events`, restore, don't bypass |
| Share mint 400s | `X-License`/`license` field missing or `SUBVOCAL_DEMO_LICENSE` unset |
| Console empty | `SUBVOCAL_API_URL`/`SUBVOCAL_API_TOKEN` on web env; check BFF logs |
| Proof page 404 | share token wrong/expired — mint via `POST /v1/reports/{id}/share` |

## Capacity notes

Baseline decode is sub-second; the store is the only shared state.
Scale API replicas horizontally behind one PG. No queue exists by
design — add one only if decode becomes model-backed and slow.
