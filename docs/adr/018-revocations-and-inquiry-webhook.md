# ADR-018: Caller-Token Revocation + Inquiry Webhook Sink

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

Two deferred items from ADR-014/017 met their trigger:

1. **Revocation.** Caller tokens are offline-verified and
   expiry-bound — a stolen or retired token stays valid until its
   `expires_at`. Rotation guidance shortened exposure but couldn't
   *kill* a live token. Pilot ops need the kill switch before a real
   floor deployment: devices get lost, operators churn.
2. **Inquiry notification.** `POST /v1/inquiries` persisted silently;
   the only signal was an admin polling `GET /v1/inquiries`. A funnel
   nobody watches is a funnel that leaks.

## Decision

### Revocation — digest-keyed denylist

- **New table `revoked_caller_tokens`** (migration `0003`):
  `token_sha256` PK, `actor`, `revoked_at`, `revoked_by`, `reason`.
  Digests only — the raw token is never persisted, so a dump carries
  nothing replayable. The digest is all the verify path needs.
- **Verify path:** `srv.auth.caller_token_digest(token)` computed in
  the request dispatch *after* signature+expiry verification; a
  revoked digest → `401 caller token revoked`. Token format is
  unchanged — existing tokens stay valid and no `jti` field is
  needed.
- **`srv.auth.inspect_caller_token`** — signature-verified payload
  *without* expiry enforcement, so an already-expired token's actor
  can still be recorded on the revocation row. `verify_caller_token`
  now delegates to it and keeps expiry + `Caller` construction.
- **Routes:** `POST /v1/auth/revocations` (admin) — body
  `{token, reason?, at?}`, verifies the token signature before
  recording (revoking garbage would let anyone plant rows);
  idempotent on digest. `GET /v1/auth/revocations` (admin) lists
  digests, actors, timestamps — never token material.
- **Audit:** `caller.revoked` event on the shared chain (platform
  scope, `tenant_id=""`), payload = digest + token actor + reason.
- **MemoryStore** holds revocations in a dict; they do not survive
  restart — acceptable, the memory store is dev/test only. Postgres
  is the durable backend.
- Revocations are **not** engine state and not part of
  `StoredState` hydration — they're service-layer policy checked
  per-request at the edge.

### Inquiry webhook — boundary without a vendor

- **`SUBVOCAL_INQUIRY_WEBHOOK`** env (or `create_server`'s
  `inquiry_webhook` param): on `inquiry.received` the server POSTs
  the full inquiry doc as JSON to the URL on a daemon thread —
  fire-and-forget after the 201 is already owed. A dead sink logs to
  stderr; it never holds the request lock or fails the intake.
- Deliberately receiver-agnostic: Slack relay, Zapier, an email
  gateway, or the buyer's own endpoint — the boundary is ours, the
  sink is theirs.

### Per-route scopes — evaluated, still deferred

Scoped tokens (`scopes: [...]` on the payload) were designed and
passed on: the surface has two duties (platform admin vs.
tenant-bound operator) and a scope matrix would add a second
authorization axis with no third duty to serve. Trigger for
revisit: a caller that needs *read-only* or *decode-only* access —
at that point add `role="viewer"` or a `scopes` claim to the same
payload format (backward-compatible: absent = role default).

## Consequences

- Compromised tokens die on demand; ops guidance shifts from
  "short expiry only" to "revoke + rotate".
- One new public-ish surface (`GET /v1/auth/revocations`) — admin-
  only, digests carry no credential material.
- The webhook introduces one outbound HTTP dependency per
  deployment — optional, env-configured, failure-isolated.
- `schema_migrations` gains `0003`; `db/schema.sql` and the live-PG
  `SCHEMA_TABLES` set updated together.

## Tests

`tests/test_revocations.py` — revoked token → 401, admin-only write
+ read, garbage rejected, idempotent, audit event carries digest not
token, webhook receives the inquiry doc, dead sink still serves 201.
