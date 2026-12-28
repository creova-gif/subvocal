# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary: field operators and their org admins running subvocal capture
sessions — a tenant's operator drives the open → close → decode → share
loop from the field console; admins provision tenants, wearers, devices,
and lexicons. Secondary: partner auditors and evaluators who verify
proof-of-decode pages and the audit chain without an account.

## Product Purpose

Subvocal decodes silent subvocal EMG (surface electromyography at the
jaw/throat) into commands and hypotheses — "the voice you don't have to
speak" — for environments where speech is impossible, unsafe, or
untrustworthy: factory floors, clinics, field ops. Success is a decode
that an evaluator can independently verify happened, with honest
rejection when the signal isn't there (rejected, not guessed).

## Positioning

Proof-of-decode is the claim a neighbor cannot copy: every decode
produces a redacted, share-token-gated proof anchored to a SHA-256
hash-chained audit trail that partners recompute client-side. Zero
audio is ever captured — only signal hashes (`SignalRef`s) leave the
capture surface. The system says "not a guess" at confidence below
threshold instead of emitting a plausible answer.

## Operating Context

- Field console (`/console`): operator-driven session loop against the
  `srv` HTTP API (memory or Postgres store).
- Proof page (`/proof/{token}`): public, redacted, no login.
- `/v1/audit`: partner-verifiable tenant-scoped audit slice.
- Caller auth: offline-verifiable HMAC bearer tokens (`admin` |
  `operator`), `SUBVOCAL_API_AUTH=required`.
- Deploys: `srv.run_pg` (init-db, seed, auth flags) + Next.js `web/`
  BFF that injects `SUBVOCAL_API_TOKEN` server-side.

## Capabilities and Constraints

- Session lifecycle: open (org-existence enforced) → close with
  `SignalRef` hashes → decode against a registered `CommandLexicon` →
  `DecodeReport` → share → `ProofOfDecode`.
- Provisioning: tenants, wearers (tenant-bound), devices, lexicons
  (platform asset, admin-only).
- Calibration pipeline and benchmark corpus exist behind the same API.
- Constraints: no raw audio ever leaves capture; share pages are
  redacted by construction; caller tokens are revocable via the
  digest denylist (ADR-018); the field console today sends
  deterministic demo windows
  in place of a real hardware stream — hardware ingest is the pilot
  dependency.

## Brand Commitments

Mineral identity built in Paper (12-page kit): bone ground, weathered
slate ink, verdigris signal, raw-copper contact; night palette for the
instrument surfaces; "honest instrument" voice — terse, measured, never
hype. Signature motif: the EMG burst trace (baseline → attack → peak →
decay). Campaign platforms: "Still Working. Never Speaking.", "Show me
the number", "Silence is a feature".

## Evidence on Hand

- `web/public/decode.fixture.json` — canonical decode fixture pinned by
  the TS↔Python contract test.
- `db/seed_demo.sql` — demo tenant/wearer for the seeded environment.
- Paper kit (12 pages): brand strategy through guidelines; marketing
  landing page 06a is the landing comp.
- ADRs 001–016 in `docs/adr/` — the product's decision record.

## Product Principles

1. Zero audio leaves the capture surface — `SignalRef` hashes only.
2. Honest measurement — rejected beats plausible.
3. Proof over claims — every decode is independently verifiable.
4. Customer data is portable — full export, ordered migrations up and
   down.
5. Public write surfaces are minimal — the only unauthenticated write
   is the pilot inquiry intake.
