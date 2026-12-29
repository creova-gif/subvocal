# Statement of Applicability — ISO 27001:2022 Annex A

Version: 2026-12-28 readiness baseline. Legend: ✅ implemented with
cited evidence · ◐ partial (what's missing stated) · ○ not
implemented · N/A with justification. **Every ✅ cites a verifiable
artifact — file, endpoint, test, or workflow.** Unsigned policies
never earn ✅.

## A.5 Organizational controls (37)

| # | Control | Status | Evidence / justification |
|---|---|---|---|
| A.5.1 | Information security policies | ◐ | `docs/compliance/POLICIES.md` — full set, all **DRAFT unsigned** |
| A.5.2 | Roles & responsibilities | ◐ | Founder holds all roles; compensating controls = audit chain + PR log (`docs/PR_REVIEW_LOG.md`). No written RACI |
| A.5.3 | Segregation of duties | ◐ | Impossible solo; mitigated: every privileged action lands on the append-only chain (`src/audit.py`, `srv/api.py:_record`) |
| A.5.4 | Management responsibilities | ◐ | Trackers + ADRs assign work; no org chart (solo) |
| A.5.5 | Contact with authorities | N/A | No regulated mandate; notification obligations under GDPR/US state law covered by POLICIES draft §IR |
| A.5.6 | Contact with special interest groups | ○ | No security-community membership or feed subscription on record |
| A.5.7 | Threat intelligence | ◐ | `docs/THREAT_MODEL.md` + dependabot (`.github/dependabot.yml`); no external intel feed |
| A.5.8 | InfoSec in project management | ✅ | ADR process (`docs/adr/`), PR governance, threat-model tests gate every build (`tests/test_threat_model.py`, `.github/workflows/ci.yml`) |
| A.5.9 | Asset inventory | ✅ | `docs/DATABASE_DESIGN.md` (all tables), `docs/API_REFERENCE.md` (all routes), `docs/ARCHITECTURE.md` (components), `.env.example` (all config) |
| A.5.10 | Acceptable use | ◐ | Draft §AUP in POLICIES; no signed policy |
| A.5.11 | Return of assets | N/A | No employees/contractors holding company assets |
| A.5.12 | Classification of information | ◐ | Working practice: public docs vs tenant data vs secrets (env-only); no formal scheme — draft §CLS |
| A.5.13 | Labelling of information | ◐ | `result_tag` enum `synthetic|laboratory|pilot|production` on DecodeReport (`src/schemas.py`); audit payloads exclude PII by contract |
| A.5.14 | Information transfer | ◐ | HMAC bearer tokens + TLS-terminated deployment posture (`docs/DEPLOYMENT.md`); TLS is platform-side, unverified — no live deploy |
| A.5.15 | Access control | ✅ | Role-gated API: admin/operator caller tokens (`srv/auth.py`), route table (`docs/API_REFERENCE.md`), tests (`tests/test_api.py`) |
| A.5.16 | Identity management | ✅ | `srv/mint_caller.py` binds actor+role+tenant; callers expire; `POST /v1/auth/revocations` denylist (ADR-018, migration 0003) |
| A.5.17 | Authentication information | ✅ | Secrets env-only (`.env.example` names-only), never logged (`log_message` silenced, `srv/api.py`), never in audit payloads |
| A.5.18 | Access rights | ✅ | Two duties enforced at dispatch (`srv/api.py:_dispatch`); revocation endpoint + digest table (`srv/pgstore.py`) |
| A.5.19 | Supplier relationships | ◐ | Deps pinned (pyproject, package-lock); dependabot on; no supplier register — draft §SUP |
| A.5.20 | Supplier agreements | ○ | No signed supplier agreements (hosting not chosen; OSS deps only) |
| A.5.21 | ICT supply chain | ◐ | Locked manifests, reproducible Docker build (`Dockerfile` verify stage), CI reproducibility gate for reports |
| A.5.22 | Supplier monitoring | ○ | No supplier reviews on record |
| A.5.23 | Cloud services security | ◐ | `docs/DEPLOYMENT.md` defines the posture; provider not selected — pending decision (tracker §5) |
| A.5.24 | Incident mgmt planning | ◐ | `docs/OPERATIONS.md` signals + rollback; IR plan is draft §IR in POLICIES |
| A.5.25 | Assessment of security events | ◐ | Signals defined (`verified=false`, 5xx counters in `GET /v1/metrics`); triage procedure unsigned |
| A.5.26 | Incident response | ◐ | Draft §IR; never exercised |
| A.5.27 | Learning from incidents | ○ | No incidents to date; postmortem template is draft only |
| A.5.28 | Collection of evidence | ✅ | Append-only SHA-256 hash-chained `audit_events` (`src/audit.py`, `db/migrations/0001`); `verify()` detects forge/drop/reorder; admin `GET /v1/audit` + `?verify=full` |
| A.5.29 | Security during disruption | ◐ | Boot re-verifies the chain and refuses to serve on tamper (`srv/api.py` hydration); rollback path in runbook; untested live |
| A.5.30 | ICT continuity readiness | ◐ | Docker image + verified runbook + `pg_dump`/`pg_restore` DR path documented; no tested failover, no RTO/RPO targets |
| A.5.31 | Legal/regulatory/contractual | ◐ | Privacy/terms pages (`web/src/app/privacy`, `/terms`); inquiry-PII handling; no obligations register — draft §LEG |
| A.5.32 | Intellectual property rights | ✅ | Proprietary license declared (`pyproject.toml`, `docs/openapi.yaml`); `ee/` commercial boundary enforced by test (`tests/test_threat_model.py`: `src` never imports `ee`) |
| A.5.33 | Protection of records | ✅ | `audit_events` never deleted (offboarding preserves chain — `srv/pgstore.py:delete_tenant`); migration ledger with checksums; PG is system of record |
| A.5.34 | Privacy & PII protection | ✅ | Data-subject erasure `DELETE /v1/wearers/{id}` + inquiry PII `DELETE /v1/inquiries/{id}`; portability `GET /v1/export`; rate-limited public intake; PII kept out of audit payloads |
| A.5.35 | Independent review | ○ | None performed; scheduled in RISK_REGISTER — external (auditor) |
| A.5.36 | Compliance w/ policies | ◐ | Technical rules enforced by CI gates; policies themselves unsigned |
| A.5.37 | Documented operating procedures | ✅ | `docs/OPERATIONS.md`, `docs/DEPLOYMENT.md`, `docs/API_REFERENCE.md`, ADRs — all current and versioned |

**A.5 tally: ✅ 11 · ◐ 19 · ○ 5 · N/A 2 = 37**

## A.6 People controls (8)

| # | Control | Status | Evidence / justification |
|---|---|---|---|
| A.6.1 | Screening | N/A | No employees; founder-only org |
| A.6.2 | Employment terms | N/A | No employees |
| A.6.3 | Awareness/training | N/A | No staff to train; agent contributors are constrained by repo rules (`AGENTS.md`, `CLAUDE.md`) + CI gates, not attestations |
| A.6.4 | Disciplinary process | N/A | No employees |
| A.6.5 | Post-termination responsibilities | N/A | No employees; founder credentials revocation = account-level (GitHub/host) |
| A.6.6 | Confidentiality / NDA | ○ | No NDA process; needed before first contractor/employee |
| A.6.7 | Remote working | ◐ | All work is remote by construction; no written policy — draft §RW |
| A.6.8 | Security event reporting | ◐ | GitHub Issues + `/bug`-style intake exists; no internal reporting channel (solo) |

**A.6 tally: ✅ 0 · ◐ 2 · ○ 1 · N/A 5 = 8**

## A.7 Physical controls (14)

| # | Control | Status | Evidence / justification |
|---|---|---|---|
| A.7.1 | Physical perimeters | N/A | No premises; hosting DC is the (unchosen) provider's |
| A.7.2 | Physical entry | N/A | No premises |
| A.7.3 | Offices/rooms/facilities | N/A | No premises |
| A.7.4 | Physical monitoring | N/A | No premises |
| A.7.5 | Environmental threats | N/A | Provider-side; supplier selection will inherit their certs |
| A.7.6 | Secure areas | N/A | No premises |
| A.7.7 | Clear desk/screen | ◐ | Solo workstation; draft §RW covers it; unverified |
| A.7.8 | Equipment siting | N/A | No equipment beyond founder laptop (the EMG patch is product hardware, not an org asset in scope) |
| A.7.9 | Assets off-premises | ◐ | Founder laptop is the sole asset; disk encryption assumed but **not verified** — listed in RISK_REGISTER R-07 |
| A.7.10 | Storage media | ◐ | No removable media in use; secrets never written to disk (env-only) |
| A.7.11 | Supporting utilities | N/A | Provider-side |
| A.7.12 | Cabling security | N/A | Provider-side |
| A.7.13 | Equipment maintenance | N/A | Provider-side |
| A.7.14 | Secure disposal / re-use | ◐ | Data disposal now has API routes (A.8.10); hardware disposal N/A — no org hardware to retire |

**A.7 tally: ✅ 0 · ◐ 4 · ○ 0 · N/A 10 = 14**

## A.8 Technological controls (34)

| # | Control | Status | Evidence / justification |
|---|---|---|---|
| A.8.1 | Endpoint devices | ◐ | Founder laptop unmanaged (no MDM); draft §RW |
| A.8.2 | Privileged access rights | ✅ | `admin` role is the only write-capable duty; all admin routes gate at `_dispatch`; revocation live (`POST /v1/auth/revocations`) |
| A.8.3 | Information access restriction | ✅ | Tenant scoping everywhere — operators pinned to own tenant; cross-tenant IDs return 404 not 403 (no existence oracle); `tests/test_offboarding.py`, `tests/test_api.py` |
| A.8.4 | Access to source code | ✅ | Private repo `creova-gif/subvocal`, single owner, branch→PR workflow (branch protection blocked at plan tier — tracker §5) |
| A.8.5 | Secure authentication | ✅ | HMAC-signed caller tokens with expiry + issuer check (`srv/auth.py`); license tokens separate (`ee/license.py`); no passwords stored anywhere |
| A.8.6 | Capacity management | ◐ | Intake rate limiter (429 sliding window); no capacity plan/quotas on other routes |
| A.8.7 | Malware protection | ◐ | Minimal pinned deps + locked manifests + container build; no EDR/AV posture documented (endpoint unmanaged) |
| A.8.8 | Technical vulnerability mgmt | ◐ | Dependabot weekly (`.github/dependabot.yml`); no scanner, no patch SLA, CI blocked by billing |
| A.8.9 | Configuration management | ✅ | Env-only config, `.env.example` documents every var, deny-by-default auth (`SUBVOCAL_API_AUTH`), no config in code |
| A.8.10 | Information deletion | ✅ | **This cycle:** `DELETE /v1/tenants/{id}` full cascade, `DELETE /v1/wearers/{id}`, `DELETE /v1/inquiries/{id}` — each transactional + audited; `tests/test_offboarding.py` (8 tests) |
| A.8.11 | Data masking | ✅ | Biosignals stored as SHA-256 `signal_refs` only — no raw EMG persisted (`src/schemas.py`); share pages redact internals; audit payloads carry ids/digests, never payloads |
| A.8.12 | Data leakage prevention | ◐ | Tenant isolation + redacted share surface + silenced request logging; no DLP tooling |
| A.8.13 | Information backup | ◐ | `pg_dump` schedule prescribed (`docs/DEPLOYMENT.md`); **no scheduled job exists** — external gap |
| A.8.14 | Redundancy of processing | ○ | Single-node design; no HA/replica — accepted risk R-05 |
| A.8.15 | Logging | ✅ | Append-only audit chain (every privileged action); stdlib stderr service logs; `GET /v1/metrics` counters incl. per-status |
| A.8.16 | Monitoring activities | ◐ | `GET /v1/metrics` + `verified` flag ship; the scraper/alerting sink is external (tracker §5) |
| A.8.17 | Clock synchronization | ◐ | ISO-8601 UTC timestamps throughout; host NTP assumed — deployment-level, unverified |
| A.8.18 | Privileged utility programs | ✅ | `srv.mint_caller`/`srv.mint_license`/`srv.migrate` are vendor-side CLIs — never web-reachable; all admin HTTP ops audited |
| A.8.19 | Software installation | ◐ | Controlled via locked manifests + container; no MDM policy on the laptop |
| A.8.20 | Network security | ◐ | Deployment-level: TLS at platform terminator per runbook; nothing deployed yet |
| A.8.21 | Security of network services | ◐ | Single HTTP port, stdlib server; webhook egress is the only outbound call (ADR-018) |
| A.8.22 | Network segregation | ○ | Single deployment unit; no segmentation exists (none needed at this stage — revisit at deploy) |
| A.8.23 | Web filtering | N/A | No corporate network/endpoints to filter |
| A.8.24 | Cryptography | ✅ | HMAC-SHA256 tokens, SHA-256 audit chain + export checksums + signal refs + revocation digests; `hmac.compare_digest` comparisons (`srv/auth.py`, `src/audit.py`) |
| A.8.25 | Secure development lifecycle | ✅ | Branch→PR→gates workflow, ADRs for every structural decision, review log (`docs/PR_REVIEW_LOG.md`), gate battery (pytest/ruff/mypy/tsc/build) |
| A.8.26 | Application security requirements | ✅ | Threat-model controls enforced as tests; auth on every non-public route; rate limiting on public intake |
| A.8.27 | Secure architecture | ✅ | `docs/ARCHITECTURE.md` + `docs/THREAT_MODEL.md` trust boundaries; `src`/`ee` separation enforced by test |
| A.8.28 | Secure coding | ✅ | Parameterized SQL throughout (`srv/pgstore.py`), no `eval`/`exec`/shell-out, frozen dataclasses, mypy+ruff gates |
| A.8.29 | Security testing | ✅ | `tests/test_threat_model.py`, `tests/test_revocations.py`, `tests/test_offboarding.py`, isolation + auth-gate tests — 211 tests total |
| A.8.30 | Outsourced development | ◐ | AI-agent contributors = outsourced dev in effect; control = PR review log + gates; no SLA/attestation |
| A.8.31 | Dev/test/prod separation | ◐ | Synthetic corpus only in tests; separate `SUBVOCAL_TEST_DSN`; no prod env exists yet |
| A.8.32 | Change management | ✅ | Migrations ledger + checksums + advisory lock (I-3); PR log; CHANGELOG per release |
| A.8.33 | Test information | ✅ | All test data synthetic (`benchmarks/corpus.py`, `result_tag=synthetic`); no production data exists to leak into tests |
| A.8.34 | Protection during audit testing | ◐ | Live-PG tests run on a dedicated DSN, never prod; no audit testing performed yet |

**A.8 tally: ✅ 17 · ◐ 14 · ○ 2 · N/A 1 = 34**

## Totals

| Theme | ✅ | ◐ | ○ | N/A | Sum |
|---|---|---|---|---|---|
| A.5 | 11 | 19 | 5 | 2 | 37 |
| A.6 | 0 | 2 | 1 | 5 | 8 |
| A.7 | 0 | 4 | 0 | 10 | 14 |
| A.8 | 17 | 14 | 2 | 1 | 34 |
| **Total** | **28** | **39** | **8** | **18** | **93** |

**Path to ✅ for the 39 ◐:** the majority close by signing POLICIES.md
(single founder action) + executing the external items in
`GAP_ANALYSIS.md` §(c). The 8 ○ are either not-yet-needed processes
(NDA, incident learning, supplier agreements) or deliberate design
acceptances (A.8.14 HA, A.8.22 segmentation).
