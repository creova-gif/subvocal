# ADR-005: Commercial `/ee` Boundary & Threat Controls

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Day 4 requires the commercial `/ee` surface — per PROJECT_SPEC.md:
5-round per-user calibration & drift compensation, multilingual
transfer-learning lexicons/decoders, and the Enterprise/MedTech OEM
compliance tier — plus executable controls for the controls documented
in `docs/THREAT_MODEL.md`. The boundary must be structural (`src/`
never imports `ee/`), the gating must be offline-verifiable, and the
controls must be tests, not prose.

## Decision
- **`ee/license.py`**: offline license tokens as
  `b64url(payload).hmac_sha256` — signed with a vendor secret supplied
  by deployment configuration, never stored in the repo. Two tiers:
  `developer` (multilingual decoder packs) and `enterprise` (adds
  calibrated per-user profiles and OEM/compliance attestations).
  `require_feature` raises `LicenseError` before any gated work runs.
- **`ee/packs.py`**: `LanguagePack` wraps a verified per-language
  `CommandLexicon`; `install_pack` requires the
  `multilingual_decoders` entitlement, rejects conflicting lexicon ids
  before mutating, and commits an `ee.lexicon.installed` audit event.
- **`ee/calibration.py`**: deterministic 5-round per-user calibration
  measurement — replays labeled decode rounds through the baseline
  classifier and reports per-round accuracy/confidence plus
  `accuracy_gain` and `confidence_drift` (the few-shot effect the
  research anchor reports). Requires `calibrated_profiles`.
- **`ee/training.py`**: the data-reuse gate for THREAT_MODEL control
  #1 — `synthetic`/`laboratory` records pass freely; `pilot`/
  `production` require a recorded, tenant-matching `TrainingConsent`.
  Always-on, not tier-gated.
- **`tests/test_threat_model.py`**: executable controls — `src/`,
  `benchmarks/`, `evals/` never `import ee`; no secret literals or
  private keys anywhere; `SignalRef` carries hashes only; tenant
  isolation enforced at session open and export.

## Consequences
- The OSS core stays Apache-2.0 and fully usable; revenue features
  gate on entitlements that verify offline (edge headsets can't phone
  home mid-shift).
- Every `/ee` mutation lands in the same hash-chained audit log as
  core actions — entitlement decisions are replayable evidence.
- The moat register can cite `multilingual_decoders` and
  `calibrated_profiles` as implemented, gated capabilities; the
  commercial moat (`M1 → M2` promotion on Day 5) has code behind it.
- The secret scan treats even test fixtures as suspect — test secrets
  are constructed, never literal.
