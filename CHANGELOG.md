# Changelog

All notable changes to `subvocal` are documented in this file.

## [Unreleased]
### Added
- Day 3 core: `benchmarks/` (synthetic three-device fleet, baseline English command lexicon, four decoder-behavior profiles, deterministic runner with test-pinned `report.json` oracle) and `evals/` (held-out labeled suite on separate library keys emitting command-classification micro P/R/F1, accuracy, and exact-match rate — likewise pinned). All artifacts tagged `synthetic`. See `docs/adr/004-benchmarks-and-held-out-evals.md`.
- Day 2 core: `src/engine.py` (deterministic in-memory lifecycle — `enroll_device → open_session → close_session → decode` — with content-derived ids, tenant/device isolation checks, a first-token baseline command classifier, and metric-carrying `DecodeReport`s) and `src/audit.py` (append-only SHA-256 hash-chained audit log with `verify()`, forged/dropped/reordered event detection, and portable canonical-JSON export). See `docs/adr/003-engine-and-audit-trail.md`.
- Day 1 core: `src/schemas.py` (frozen dataclass domain model — tenants, devices, wearers, EMG capture sessions with electrode channel layouts, hash-referenced signal windows, decoded utterances, decoder reports tagged `synthetic|laboratory|pilot|production`) and `src/export.py` (deterministic canonical-JSON tenant export with per-record SHA-256 checksums, tenant-isolation enforcement, tamper detection on parse). 23 contract tests. See `docs/adr/002-day1-schemas-and-portable-exports.md`.
- Build-ready repository scaffolding: `pyproject.toml`, `CONTRIBUTING.md`, `CHANGELOG.md`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `docs/adr/`, and unit-tested `src/core.py`.
- Full governance & moat pack (`README.md`, `PROJECT_SPEC.md`, `TASKS.md`, `docs/MOAT.md`, `docs/THREAT_MODEL.md`, `docs/strategy/moat_register.yaml`, and `docs/word/subvocal-build-spec.docx`).
