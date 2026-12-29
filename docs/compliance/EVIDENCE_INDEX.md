# Evidence Index — Auditor Request → Concrete Artifact

Every entry is a verifiable artifact in the repo (or explicitly
marked external). Nothing here is aspirational.

## Governance & ISMS

| Auditor asks for | Artifact |
|---|---|
| ISMS scope | `docs/compliance/ISMS_SCOPE.md` |
| Gap analysis | `docs/compliance/GAP_ANALYSIS.md` |
| Statement of Applicability | `docs/compliance/STATEMENT_OF_APPLICABILITY.md` (93 controls, counts sum) |
| Risk register | `docs/compliance/RISK_REGISTER.md` |
| Policy set | `docs/compliance/POLICIES.md` (**DRAFT — unsigned**) |
| Threat model | `docs/THREAT_MODEL.md` + executable version `tests/test_threat_model.py` |
| Design decisions | `docs/adr/` (18 ADRs) |
| Change log | `CHANGELOG.md`, `docs/PR_REVIEW_LOG.md`, git history |

## Technical operation

| Auditor asks for | Artifact |
|---|---|
| Access control model | `srv/auth.py`, `docs/API_REFERENCE.md` role column, `tests/test_api.py` |
| Authentication mechanism | `srv/auth.py` (HMAC + expiry), `srv/mint_caller.py`, `srv/mint_license.py` |
| Token revocation | `db/migrations/0003_caller_token_revocations.sql`, `srv/api.py:revoke_caller_token`, `tests/test_revocations.py`, ADR-018 |
| Audit trail | `src/audit.py` (chain + `verify()`), `audit_events` table, `GET /v1/audit` |
| Privileged-action logging | `srv/api.py:_record` — every mutation op appends; new ops this cycle: `tenant.exported`, `tenant.offboarded`, `wearer.erased`, `inquiry.erased` |
| Tenant isolation | `srv/api.py` pinning logic, `tests/test_api.py`, `tests/test_offboarding.py` |
| Data export / portability | `src/export.py`, `GET /v1/export`, checksum manifest |
| Data deletion / erasure | `DELETE /v1/tenants|wearers|inquiries/{id}`, `srv/store.py` + `srv/pgstore.py` delete methods, `tests/test_offboarding.py` |
| Rate limiting / abuse | `srv/api.py` intake limiter (429 sliding window), env knobs |
| Secrets handling | `.env.example` (names only), `srv/api.py` silenced `log_message`, threat-model no-secrets test |
| Monitoring surface | `GET /v1/metrics`, `tests/test_metrics.py`, `docs/OPERATIONS.md` |
| Backup/DR procedure | `docs/DEPLOYMENT.md` §Backup&DR (pg_dump/pg_restore) — *scheduled job: external gap* |
| Migration integrity | `srv/migrate.py` ledger + `pg_advisory_lock` (I-3) |
| Secure SDLC | `.github/workflows/ci.yml`, ruff/mypy/pytest gates, `docs/PR_REVIEW_LOG.md` |
| Vulnerability mgmt | `.github/dependabot.yml` (weekly pip/npm/actions) |
| API contract | `docs/openapi.yaml` (OpenAPI 3.1, full route table) |
| Deployment posture | `docs/DEPLOYMENT.md`, `Dockerfile` (multi-stage verify), `docs/OPERATIONS.md` |
| Test evidence | 211 tests + 69 subtests; `tests/test_threat_model.py`, `test_revocations.py`, `test_offboarding.py`, `test_metrics.py` |

## Boundaries & honest gaps

| Auditor asks for | State |
|---|---|
| Signed policies | **Not yet** — `POLICIES.md` is DRAFT; signature block awaits founder |
| Internal-audit records | None — first audit = this pass; cadence in POLICIES §MON |
| Management-review minutes | None — first review scheduled at signature |
| Production logs/uptime | None — nothing deployed (tracker §5) |
| Backup execution records | Runbook only — no scheduled job exists |
| Branch protection config | Blocked at GitHub plan tier (needs Pro or public repo) |
| Supplier certificates | Deploy host not yet selected |
| Certification | Not engaged — stage-1 after signing + ~3 months operating records |
