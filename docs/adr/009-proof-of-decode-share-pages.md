# ADR-009: Public Proof-of-Decode Pages — Share Tokens & License Gate

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
A decoded `DecodeReport` — the unit of measured work the platform
produces — must be publishable as a link anyone can open: no login,
no tenant dashboard. OEM integrators and auditors verify platform
quality in public. That needs three things: a credential bound to one
report (not the tenant), a redacted public view of a `DecodeReport`,
and a license gate so the surface stays a paid feature
(`Feature.OEM_COMPLIANCE`, already in `ee/license.py` at the
enterprise tier — the compliance/attestation surface).

## Decision
- **`srv/share.py`** — share tokens use the same offline-verifiable
  format as license tokens: `b64url(canonical_payload).hmac_sha256`.
  Payload is `{kind: "share", report_id, issued_at}` — the `kind` tag
  separates domains so a license token can never verify as a share
  token and vice versa. Tokens are bearer-scoped to exactly one
  report; they are not revocable (pilot scope — revocation lists are
  a provisioning concern).
- **`POST /v1/reports/{id}/share`** — license-gated mint. The caller
  presents a license token (`license` field or `X-License` header);
  the API verifies signature + expiry against the deployment secret
  and requires `Feature.OEM_COMPLIANCE` via
  `ee.license.require_feature`. `now` is caller-supplied (default:
  wall clock) so tests stay deterministic and audit honesty is
  preserved. Check order: feature-configured → report exists (404) →
  license valid (403) — a not-configured deployment rejects uniformly
  instead of leaking entity existence.
- **`GET /v1/share/{token}`** — public, unauthenticated. Verifies the
  token and returns `proof_of_decode_doc`: a deliberately redacted
  view (decoder profile, model version, metric name/value pairs,
  result tag, issued_at) plus an `attestation` anchor — the
  `session.decoded` audit event's `seq`/`digest`. No tenant
  internals, no wearer identity, no utterance transcripts, no signal
  hashes.
- **Single deployment secret** — `SUBVOCAL_API_SECRET` signs both
  license and share tokens in the pilot config (the same secret that
  already gates `/v1/packs/install`). Domain separation is the
  payload's `kind`/shape, not the key. Split secrets land with real
  provisioning.
- **`srv/mint_license.py`** — vendor-side CLI that mints license
  tokens via `ee.license.issue_license`; secrets from env only.

## Consequences
- The enterprise tier's compliance surface is now exercisable
  end-to-end: decode → mint → public redacted view with a
  chain-verified attestation anchor.
- Deny-by-default holds: no `SUBVOCAL_API_SECRET` → sharing is off;
  no/invalid/expired/wrong-tier license → 403; forged share token →
  403; well-formed token for a missing report → 404.
- Revocation, per-tenant secrets, and expiry on share tokens are
  deliberately deferred to provisioning — documented pilot scope.
