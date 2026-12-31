# Subvocal — Ultra-Low-Power Silent-Speech EMG Wearable Interface

[![CI](https://github.com/creova-gif/subvocal/actions/workflows/ci.yml/badge.svg)](https://github.com/creova-gif/subvocal/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/creova-gif/subvocal)](https://github.com/creova-gif/subvocal/releases)
[![License](https://img.shields.io/badge/license-Apache--2.0%20open--core-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-3776AB)](pyproject.toml)

Silent-speech interface: a jaw/neck EMG patch + decoder turns mouthed,
unvoiced words into text and agent commands — with **proof-of-decode**:
every decode produces a partner-verifiable artifact anchored to a
SHA-256 hash-chained audit trail that anyone can recompute.

Built for environments where speech is impossible, unsafe, or
untrusted — factory floors, sterile clinics, field ops — and for
speech-impaired users (ALS, stroke, laryngectomy).

## Quickstart

```bash
pip install -e ".[dev]"          # engine + API + tests
python -m pytest tests -q        # 211 tests, all green
python -m srv.api --port 8321    # in-memory API; run_pg for Postgres
```

Web console + marketing site: `cd web && npm install && npm run dev`.

## What's inside

| Layer | Where | Notes |
|---|---|---|
| Decode engine | `src/` | enroll → open → close → decode; rejection-not-guessing; canonical exports |
| HTTP API | `srv/` | stdlib server, caller-token auth, tenant isolation, rate-limited intake |
| Persistence | `db/`, `srv/pgstore.py` | Postgres, ordered paired migrations, boot-time chain re-verify |
| Commercial | `ee/` | license tokens, language packs, calibration, consent-scoped training gate |
| Web | `web/` | Next.js console + marketing + public `/proof/[token]` pages |
| Compliance | `docs/compliance/` | ISO 27001:2022 readiness suite — SoA (93 controls), risk register, policies |

Every privileged action — provisioning, decode, revocation, export,
erasure — lands on the append-only audit chain. Tenant offboarding
(`DELETE /v1/tenants/{id}`), data-subject erasure, and full-portability
export (`GET /v1/export`) are first-class routes, not afterthoughts.

## Docs

- `docs/ARCHITECTURE.md` · `docs/API_REFERENCE.md` · `docs/openapi.yaml`
- `docs/DEPLOYMENT.md` (runbook) · `docs/OPERATIONS.md` · `docs/DEMO.md`
- `docs/THREAT_MODEL.md` · `docs/SECURITY.md` · `docs/compliance/`
- `docs/PARTNER_KIT.md` · `scripts/partner_kit.sh` — concierge onboarding
- `clients/python/` — generated typed client (from `docs/openapi.yaml`)
- `docs/adr/` — 18 decision records · `PRODUCT_COMPLETION_TRACKER.md`
  (honest gate table)

## Status

`v0.1.0` released — pilot stage. See the tracker for the verified
gate matrix and the external blockers that remain (deploy target,
monitoring sink, field gate).

## Research basis

2026 wearable EMG silent-speech work (arXiv:2603.02847) reached
67–73% accuracy after five fine-tuning rounds on ultra-low-power
hardware; heterogeneous EEG/EMG transfer learning reached 95.3% word
accuracy in healthy participants and 54.5% in a speech-impaired
patient (vs. 70.1% / 13.2% single-subject baselines).

## License

Apache-2.0 open core — `src/`, `srv/`, `db/`, `web/`, `benchmarks/`,
`evals/` are Apache-2.0. Modules under `ee/` are governed by separate
commercial terms (see `LICENSE`).
