# ADR-014: Caller Auth Tokens — Tenant-Scoped Bearer Credentials

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
Until now the API's only boundary was its deployment URL: any client
that could reach the port could call any route, and the `X-Actor`
header — which lands verbatim in the audit chain — was
client-asserted. Provisioning (ADR-013) made tenant/wearer rows real,
but nothing stopped tenant A's operator from reading or writing
tenant B's sessions, reports, devices, or calibration data, or from
attributing its writes to an arbitrary actor string.

The pilot doesn't need an identity provider, but it does need:
requests bound to an organization, writes attributable to a
token-issued actor, and a way to distinguish org provisioning
(admin) from day-to-day operation (operator).

## Decision
- **`srv/auth.py` — caller tokens** in the established
  `b64url(canonical).hmac_sha256` format, verified against the same
  `SUBVOCAL_API_SECRET` as license and share tokens. Payload carries
  `kind="caller"` (domain separation — a share or license token can
  never authenticate), `actor`, `tenant_id`, `role`, `issued_at`,
  `expires_at`. Minted vendor-side via `python -m srv.mint_caller`.
- **Two roles.** `admin` is cross-tenant (`tenant_id` must be unset):
  it provisions tenants, registers platform lexicons, installs /ee
  packs, and reads every roster. `operator` is bound to one
  `tenant_id`: it provisions wearers and devices, runs sessions,
  decodes, records calibration — all within its tenant.
- **Opt-in enforcement.** `SUBVOCAL_API_AUTH=required` (or
  `--require-auth` on `srv.api` / `srv.run_pg`) turns the gate on;
  default deployments stay open and unchanged. `GET /healthz` and
  `GET /v1/share/{token}` remain public — liveness and the proof
  surface are deliberately token-free.
- **The token is the actor.** When auth is required, `X-Actor` is
  ignored and audit events record `caller.actor` — audit identity is
  no longer forgeable by the request.
- **Two refusal postures.** A caller *declaring* a tenant it can't
  act on (body `tenant_id`, wearer/device record) gets **403** —
  intent was stated and refused. An id-addressed resource belonging
  to another tenant gets **404** — a 403 would reveal the row
  exists. List endpoints filter silently to the caller's scope; a
  foreign `?tenant=` query param is ignored, not honored.
- **Device enrollment joins the org boundary.** `POST /v1/devices`
  now 404s an unknown `tenant_id`, matching the session/wearer
  posture from ADR-013 — Postgres already refused via FK;
  MemoryStore no longer diverges.

## Consequences
- The console's BFF routes inject `Authorization: Bearer
  $SUBVOCAL_API_TOKEN` server-side (new `web/lib/upstream.ts`
  shared helper); the credential never ships to the browser, and
  when auth is off nothing changes client-side.
- Open mode is untouched — all pre-existing tests run
  `auth_required=False`. `tests/test_auth.py` pins the new
  contract: token mint/verify edge cases, 401 gate, public routes,
  admin/operator write surfaces, list filtering, cross-tenant 404s,
  and `TestOpenModeUnchanged` as a regression guard.
- **Deferred:** token revocation (tokens are expiry-bound only —
  keep `expires_at` short in pilots), per-route scopes beyond the
  two roles, tenant-scoped license bindings, and rate limiting.
