# ADR-013: Org Provisioning — Tenant/Wearer API and Existence Checks

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
Until now the only way a `Tenant` or `Wearer` row existed was a
hand-written SQL seed (`db/seed_demo.sql`). The API accepted
`POST /v1/devices` and `POST /v1/lexicons` but had no path to
onboard an organization or a person wearing a patch — the two
rows every other record foreign-keys to.

That gap produced an inconsistent failure mode. On Postgres,
`POST /v1/sessions` with an unknown `wearer_id` died inside the
driver with a foreign-key violation and surfaced as a bare 500;
on `MemoryStore` the same call silently succeeded, because the
in-memory store never modeled org rows at all. Same request, two
different contracts — and the console hardcoded `demo-tenant` /
`demo-wearer-01` because there was no way to list what exists.

## Decision
- **Org rows join the Store port.** `put_tenant`, `put_wearer`,
  `get_tenant`, `get_wearer`, `list_tenants`, `list_wearers` are
  implemented on both `MemoryStore` and `PostgresStore`, so both
  backends enforce the same contract.
- **`POST /v1/tenants` and `POST /v1/wearers`** share the
  `{"record", "at"}` envelope used by devices and lexicons.
  `_provision` validates the doc via `_typed`, treats a re-post of
  identical content as idempotent (returns the stored row),
  answers **409** on a conflicting re-post under the same id, and
  **404**s a wearer whose `tenant_id` is unknown.
- **Provisioning is an audited event.** Each accepted write appends
  a `tenant.provisioned` / `wearer.provisioned` event to the hash
  chain via `engine.audit` + `store.append_audit`. The engine
  deliberately does not model org rows — same posture as
  calibration rounds: the service layer owns them, the ledger sees
  them.
- **`GET /v1/tenants` and `GET /v1/wearers?tenant=`** expose the
  rosters so clients can enumerate instead of hardcode.
- **`open_session` enforces existence.** Unknown `tenant_id` or
  `wearer_id` answers **404** on both backends — Postgres no longer
  relies on the FK to fail loud, MemoryStore no longer accepts
  ghosts. A wearer is additionally checked against the requested
  tenant (a real wearer under a different tenant is still a 404).

## Consequences
- The console's tenant/wearer pickers are `<select>`s populated
  from `GET /v1/tenants` + `GET /v1/wearers` through new BFF
  proxies; nothing org-shaped is typed by hand.
- Device rows are still writable without a tenant check (enrolled
  hardware can predate its org record; the FK remains the
  database-level backstop). Sessions — where a human attaches —
  are the enforcement point.
- Both backends now fail the same way, which is what the wire
  contract tests actually pin.
- **Deferred:** org-scoped auth (who may provision vs. read —
  deployment-URL remains the perimeter), device↔tenant existence
  enforcement, and org deprovisioning.
