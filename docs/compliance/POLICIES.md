# Subvocal Information Security Policies

> **STATUS: DRAFT — pending founder signature.**
> None of the following is operating evidence until signed and dated
> below. SoA controls citing this document remain ◐ until then.
>
> Signed: ____________________  Date: ____________  Review due: ________

Applies to the ISMS scope in `ISMS_SCOPE.md` (Option B: platform).
Owner of every policy: founder.

## §ISP — Information Security Policy (parent)

Subvocal protects tenant data, wearer data, and inquiry PII with
control-first engineering: every privileged action is auditable on an
append-only chain, every data class has an owner, every external
claim cites evidence. The ISMS follows ISO 27001:2022; the SoA and
risk register are the living record.

## §ACC — Access Control

- Two duties only: `admin` (platform) and `operator` (tenant-scoped).
  No third duty until a real use case forces it (ADR-018).
- Caller tokens: HMAC-signed, expiring, revocable via
  `POST /v1/auth/revocations`. Minting is vendor-side only
  (`srv.mint_caller`) — never via the API.
- Operators are pinned to their own tenant; foreign-tenant ids get
  404, never 403 (no existence oracle).
- Admin mutations are audit-chained. Unaudited admin actions are a
  defect, not a shortcut.

## §CLS — Classification & Handling

| Class | Examples | Handling |
|---|---|---|
| Secret | `SUBVOCAL_API_SECRET`, DSNs, license key | env only; never logged, committed, or in audit payloads |
| Confidential | wearer records, utterances, session data | tenant-scoped access; export/erasure via API |
| Internal | audit events, metrics, configs | admin-gated read |
| Public | docs, website, share pages | redacted views only — share pages never expose internals |

- Raw biosignals are **never persisted** — `signal_refs` hold SHA-256
  references only.

## §DM — Data Management (incl. retention, portable exit, erasure)

- Postgres is the system of record. `audit_events` are never deleted —
  they are the integrity spine; offboarding removes tenant data but
  keeps the chain (documented, deliberate).
- **Retention schedule (DRAFT values — founder to set real ones):**
  inquiries 12 months or until erased; session/report data for the
  tenant relationship + 90 days post-offboard unless export pending;
  audit chain retained indefinitely (integrity, not content).
- **Portability:** `GET /v1/export` — every tenant can take their full
  canonical bundle at will. No lock-in by design (Day-1 moat).
- **Erasure:** `DELETE /v1/wearers/{id}` (data subject),
  `DELETE /v1/inquiries/{id}` (intake PII),
  `DELETE /v1/tenants/{id}` (offboard). Each emits an audit event with
  row counts — proof of erasure without retaining the erased data.

## §IR — Incident Response

- **Detect:** `GET /v1/audit?verify=full` returns `verified:false`;
  `GET /v1/metrics` 5xx/4xx counters; webhook sink silence.
- **Contain:** revoke suspect caller tokens (`POST /v1/auth/revocations`);
  deny-by-default if auth secret is suspect (rotate → re-mint → revoke
  old digests).
- **Recover:** `pg_restore` → boot → chain re-verify is the integrity
  gate before serving again.
- **Report:** chain-verified audit export is the evidence bundle;
  breach-notification duty per §LEG (72h GDPR posture where
  applicable; inquiry PII is the only external-party data held).
- **Learn:** postmortem → ADR or tracker issue → RISK_REGISTER update.

## §SUP — Suppliers & Supply Chain

- Suppliers: GitHub (repo/CI), PyPI + npm (deps), Docker Hub (base
  images), deploy host (TBD — selection must weigh their ISO/SOC2).
- Controls: locked manifests, dependabot weekly, container-verified
  builds, private repo.
- No supplier gets tenant data. No tenant data leaves the platform
  except: tenant's own `GET /v1/export`, redacted share pages, the
  inquiry webhook (founder-chosen sink).

## §BCP — Business Continuity

- RTO/RPO: **DRAFT targets — RTO 24h / RPO 24h** (pg_dump daily when
  deployed; nothing scheduled today — honest external gap).
- DR path: `pg_restore` → `run_pg` boot → hydration + chain verify →
  serve. Documented in `docs/DEPLOYMENT.md`.
- Single-node accepted risk (R-05) until first paying tenant, at
  which point HA re-enters the register for treatment.

## §RW — Remote Work / Endpoint

- Founder laptop: FileVault on, automatic updates, screen lock ≤5 min,
  no secrets outside env vars + password manager. **Verify FileVault
  before signing** (R-07).
- AI-agent contributors run inside the repo + CI gates; their
  privileges are the PR workflow's, nothing more.
- On laptop loss/theft: rotate `SUBVOCAL_API_SECRET`, revoke all live
  caller tokens, re-mint.

## §LEG — Legal & Regulatory

- Applicable: GDPR-equivalent posture for wearer/inquiry PII
  (erasure + export shipped), US state breach-notification where
  applicable, customer DPAs once enterprise pilots sign.
- Commitments already in product: privacy/terms pages, canonical
  export (portability), erasure routes, PII-free audit payloads.
- Register of obligations: maintained in tracker §5 + this section.

## §CHM — Change Management

- Every change: branch → PR → gate battery → review-log entry →
  merge. Migrations carry checksums + advisory lock.
- Emergency changes follow the same path; there is no
  push-to-main backdoor.

## §MON — Monitoring, Audit & Review

- `GET /v1/metrics` (admin) scraped by monitoring sink once
  provisioned; `verified=false` on the chain is page-worthy.
- Internal audit: first pass = this readiness cycle; next scheduled
  at POLICIES signature + quarterly thereafter.
- Management review: quarterly; inputs = RISK_REGISTER, metrics,
  incidents, SoA drift; outputs = register updates + SoA restamp.

---
*End of policy set. Signature block above governs all sections.*
