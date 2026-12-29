# ISO 27001:2022 Gap Analysis — Subvocal

Date: 2026-12-28 (readiness pass). Baseline: `main` @ post-PR #6 +
the offboarding/erasure work in this cycle. Method: read the code and
the runbooks, not the intent. Every "operating" claim below cites an
artifact; unsigned paperwork is marked DRAFT.

## Organization profile

Single founder + AI-agent contributors. No employees, no offices, no
production deployment yet, no external customers on live data. The
platform itself is pre-revenue pilot stage. This profile decides most
N/A markings — it is a fact about the org, not a failing.

## Clause-by-clause

### Clause 4 — Context of the organization
- Interested parties identified: wearers (data subjects), pilot
  partners (tenants), inquiry submitters (PII in `partner_inquiries`),
  founder (operator), hosting/CI suppliers (GitHub, Docker, PyPI, npm).
- **Gap:** no documented interested-parties register beyond
  `docs/THREAT_MODEL.md` actors + this file → **config gap** (drafted
  in `ISMS_SCOPE.md`).

### Clause 5 — Leadership
- Founder holds all ISMS roles (no segregation possible — compensating
  control: append-only hash-chained audit + PR review log).
- **Gap:** policy set exists only as unsigned drafts → see
  `POLICIES.md`, every page marked **DRAFT pending founder signature**.
  Paperwork is intent, not operating evidence.

### Clause 6 — Planning
- **Operating:** `docs/THREAT_MODEL.md` + `tests/test_threat_model.py`
  make controls executable; `docs/compliance/RISK_REGISTER.md` (this
  pass) scores L×I seeded from the threat model.
- **Gap:** no risk-treatment owner cadence — first review date set in
  RISK_REGISTER but no recurring calendar exists (external/process).

### Clause 7 — Support
- **Operating:** repo hygiene, `.env.example`, CI workflow,
  dependabot, CONTRIBUTING/AGENTS rules for agent contributors.
- **Gap:** competence/awareness records — founder-only org, marked
  N/A in SoA for people controls; AI-agent "competence" is enforced
  by gates (pytest/ruff/mypy) not attestations.

### Clause 8 — Operation
- **Operating:** auth gates, tenant isolation, rate-limited intake,
  hash-chained audit, migration ledger + advisory lock, export,
  **new this pass:** offboard + erasure routes (previously absent —
  the largest single finding).
- **Gap:** no deployed environment → operational records (the kind a
  certifier wants to see accrued over months) cannot exist yet.
  External/process gap, listed honestly.

### Clause 9 — Performance evaluation
- **Operating:** `GET /v1/metrics` (admin), CI gate battery,
  review log (`docs/PR_REVIEW_LOG.md`).
- **Gap:** no internal audit performed; no management review held.
  Both are *scheduled* in `RISK_REGISTER.md`/`POLICIES.md` but produce
  no records until executed — external/process gap.

### Clause 10 — Improvement
- **Operating:** ADR process + issue register in
  `PRODUCT_COMPLETION_TRACKER.md` capture nonconformity → fix loop
  (e.g. I-1..I-6 all closed or ADR-deferred).
- **Gap:** no corrective-action template → folded into POLICIES
  (draft).

## Annex A summary (see STATEMENT_OF_APPLICABILITY.md for all 93)

| Theme | ✅ | ◐ | ○ | N/A |
|---|---|---|---|---|
| A.5 Organizational (37) | 11 | 19 | 5 | 2 |
| A.6 People (8) | 0 | 2 | 1 | 5 |
| A.7 Physical (14) | 0 | 4 | 0 | 10 |
| A.8 Technological (34) | 17 | 14 | 2 | 1 |
| **Total (93)** | **28** | **39** | **8** | **18** |

## Three-bucket gap report

### (a) Code gaps — implemented in this cycle
| Gap found in code | Shipped | Evidence |
|---|---|---|
| No tenant offboarding anywhere (creation only — the predicted #1 hidden gap) | `DELETE /v1/tenants/{id}` ordered cascade, `tenant.offboarded` event | `srv/api.py`, `srv/store.py`, `srv/pgstore.py`, `tests/test_offboarding.py` |
| No data-subject erasure | `DELETE /v1/wearers/{id}` (tenant-scoped, 404-not-403), `wearer.erased` | same |
| No inquiry-PII deletion | `DELETE /v1/inquiries/{id}` (admin), `inquiry.erased` | same |
| Export was library-only (no HTTP path; DEPLOYMENT.md admitted it) | `GET /v1/export` caller-scoped, `tenant.exported` | same |
| Stale claims | DEPLOYMENT/SECURITY/API_REFERENCE/openapi synced | this PR |

### (b) Config/runbook gaps — drafted in this cycle
| Gap | Artifact |
|---|---|
| No compliance suite | `docs/compliance/` (six docs incl. this one) |
| No written policies | `POLICIES.md` — **all DRAFT, unsigned** |
| No risk register | `RISK_REGISTER.md` (L×I, seeded from threat model) |
| No scope statement | `ISMS_SCOPE.md` (org vs platform + recommendation) |
| No auditor mapping | `EVIDENCE_INDEX.md` |
| Retention schedule uncodified | retention section in `POLICIES.md` (draft) |

### (c) External/process gaps — honest list, no workaround claims
| Gap | Why it can't be shipped from the repo |
|---|---|
| Internal audit (9.2) + management review (9.3) records | Require execution + minutes over time; scheduled, not yet held |
| Certification body stage-1/stage-2 | Requires engaged auditor + a scoped, deployed ISMS |
| Operating-record accrual | Certifiers want ~3 months of logs/reviews; nothing is deployed |
| Founder signature on policies | POLICIES.md is unsigned → every policy control stays ◐, not ✅ |
| Backup schedule execution | `pg_dump` documented in runbook; no scheduled job exists anywhere |
| Monitoring sink | `GET /v1/metrics` ships; the scraper/alerting side is external |
| GH Actions billing + branch protection | Account-tier blockers (tracked in tracker §5) |
