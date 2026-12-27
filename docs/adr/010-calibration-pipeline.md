# ADR-010: Calibration Pipeline — Persisted Rounds to `calibrate()`

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The moat's per-user calibration surface — the 5-round fine-tuning
claim from PROJECT_SPEC §2 — shipped Day 4 as `ee/calibration.py` but
was unreachable from the service layer: nothing could record a
`CalibrationRound` or invoke `calibrate` over persisted data. This
wires the calibration loop in.

## Decision
- **`calibration_rounds` table** — one labeled round per wearer
  (`(wearer_id, ordinal)` PK, upsert = latest write wins; the audit
  chain attests every write, so corrections stay honest). `session_id`
  is required provenance: the session supplies the `tenant_id` /
  `wearer_id` binding, so rounds can never be recorded against a
  tenant the wearer isn't part of. `hypotheses`/`expected` are `jsonb`
  (hypothesis docs + `CommandKind`-or-null labels).
- **`Store.put_calibration_round` / `list_calibration_rounds`** — the
  port grows round persistence (`ee.calibration.CalibrationRound` —
  `srv` may import `ee`; only `src/` is boundary-protected). Not part
  of `StoredState` — rounds are calibration inputs, not engine state;
  rehydration doesn't need them.
- **`POST /v1/calibration/rounds`** — records one labeled round.
  Order: unknown session → 404, license verified +
  `Feature.CALIBRATED_PROFILES` required (enterprise tier) → 403,
  bad ordinal/labels/mismatched lengths → 400. Audit-first ordering
  (ADR-007): a `calibration.round.recorded` event is chained *before*
  the entity write so a failed write can't gap the chain. Tenant +
  wearer are derived from the session, not caller-supplied.
- **`GET /v1/calibration?wearer=<id>&tag=<result_tag>`** — license-
  gated (`X-License` header); `tag` is *required* — the methodology
  forbids calibration results that can't state which data class they
  ran on (pilot/production never masquerade as synthetic). Returns the
  `CalibrationReport` (per-round accuracy/confidence, accuracy_gain,
  confidence_drift) over the persisted rounds; anything but exactly 5
  rounds indexed 1..5 → 400.
- **License transport** — `X-License` header for both endpoints
  (`POST /v1/calibration/rounds` also accepts `license` in the body,
  matching the share endpoint's convention). `recorded_at`/`now` stay
  caller-supplied with wall-clock default.

## Consequences
- The calibration loop is exercisable end-to-end with pilot data:
  decode → labeled rounds → calibrated gain/drift metrics, all
  entitlement-gated and chain-attested.
- Deny-by-default holds: no license → 403; developer tier → 403
  (`calibrated_profiles` is enterprise-only); forged/expired → 403;
  unknown session → 404.
- Enterprise calibration is the second `srv` surface that serves a
  read-only `ee` computation — the closed-core boundary now spans
  license issuance, pack install, share minting, and calibration.
