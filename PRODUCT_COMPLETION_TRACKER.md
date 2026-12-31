# Product Completion Tracker — subvocal

Tracks the Master Directive requirements against shipped state.
Updated: current session. Statuses: ✅ done · 🟡 partial · ⬜ open ·
⛔ externally blocked.

## 1. Initial assessment

**What the product is.** Subvocal decodes silent subvocal EMG into
commands/hypotheses for environments where speech is impossible,
unsafe, or untrusted (factory floors, clinics, field ops). The
differentiating claim is *proof-of-decode*: every decode produces a
redacted share page anchored to a SHA-256 hash-chained audit trail
that partners recompute client-side.

**Working today (verified).**

- Core engine (`src/`): session open → close → decode pipeline,
  rejection-not-guessing semantics, hash-chained audit trail,
  canonical export bundles (Day-1 portability).
- API (`srv/`): stdlib HTTP layer, 25+ routes, caller-token auth
  (opt-in via `SUBVOCAL_API_AUTH=required`), tenant isolation,
  license-gated ee surfaces, share-token minting.
- Persistence (`db/` + `srv/pgstore.py`): Postgres store, ordered
  paired migrations, boot-time hydration + audit-chain re-verify.
- Web (`web/`): marketing site (/, /product, /docs, /pilot,
  /privacy, /terms), field console at /console (live instrument per
  kit 04a), public proof pages at /proof/[token] (kit 04d).
- Quality gates: 200 tests + 69 subtests, ruff, mypy (CI scope),
  tsc, `next build` — all green at head.
- Release: `CHANGELOG.md` `[0.1.0]` cut 2026-12-28 — first packaged
  release (no prior tags/releases existed).

**Incomplete / debt / risks.**

| Item | Kind | State |
| --- | --- | --- |
| ~~Caller-token revocation~~ | resolved | Digest denylist + `POST /v1/auth/revocations` (ADR-018) |
| Per-route scopes on tokens | deferred w/ trigger | Evaluated in ADR-018; add when a third duty exists |
| ~~Migration locking~~ | resolved | `pg_advisory_lock` on apply + rollback |
| ~~Inquiry notification hook~~ | resolved | `SUBVOCAL_INQUIRY_WEBHOOK` sink (ADR-018) |
| ~~No offboard/erasure path~~ | resolved | `DELETE /v1/{tenants,wearers,inquiries}/{id}` + `GET /v1/export`; `tenant.offboarded`/`wearer.erased`/`inquiry.erased`/`tenant.exported` events on the chain |
| ISO 27001 readiness | docs | `docs/compliance/` suite — GAP_ANALYSIS, SoA (93 controls: 28✅/39◐/8○/18N/A), ISMS_SCOPE, RISK_REGISTER, POLICIES (unsigned DRAFT), EVIDENCE_INDEX |
| ~~GH Actions billing~~ | resolved | Public repo → Actions minutes free; CI green on PR #19 |
| ~~Branch protection~~ | resolved | `main`: PRs required (0 approvals, solo), `test`+`web` checks required, linear history, squash-only, no force-push |
| ~~No offboard/erasure path~~ | resolved | shipped in ISO pass (PR #18) |
| Repo visibility | done | **Public** since this pass — README rebuilt as landing page, CODE_OF_CONDUCT added (community health ~100%) |
| Deploy target | release | ⛔ No authorized host/credentials. `docs/DEPLOYMENT.md` is verified runbook; Dockerfile + CI repro image exist |
| Monitoring sink | release | ⛔ Scrape surface ready — `GET /v1/metrics` (admin counters); no provisioned sink |
| M3 field gate | product | ⛔ Requires real wearers + captures; harness is synthetic |

## 2. Release-readiness gates (§15)

| Gate | Status | Evidence |
| --- | --- | --- |
| Product | ✅ | open/close/decode/share loop end-to-end on real API |
| Architecture | ✅ | ADRs 001–018 + `docs/architecture/MOAT_ARCHITECTURE.md` + `docs/ARCHITECTURE.md` |
| Backend | ✅ | engine + stdlib API + ee boundary; real business logic |
| Database | ✅ | 13-table schema, paired migrations, hydration verified |
| Frontend | ✅ | kit-fidelity pass `5c2aac8`; verified vs Paper artboards |
| Brand | ✅ | Paper kit `01MAVHXB0JEDJ3QPSMP575JVFR` authoritative; tokens/fonts aligned |
| Design system | ✅ | `DESIGN.md` + CSS tokens = implementation mirror of kit |
| Paper Design | ✅ | 06a/04a/04d adopted; kit inspected page-by-page |
| Marketing | ✅ | site live w/ honest claims — hero stats are verifiables (test count, hash chain, zero-audio), `/product` states decode is caller-supplied |
| Security | ✅ | auth, tenant isolation, license gating; residual items above |
| Quality | ✅ | all gates green |
| Performance | ✅ | first-load JS 103–107 kB measured (budget: <200 kB); baseline decode sub-second |
| Accessibility | ✅ | manual audit: landmarks, labels on all controls, focus-visible, reduced-motion, live regions — fixes shipped this cycle |
| Repository | ✅ | README/CONTRIBUTING/SECURITY/CHANGELOG/docs/ |
| GitHub | ✅ | public repo; branch protection on `main` (PRs + `test`/`web` checks required, linear history); CI green |
| Deployment | ⛔ | verified runbook + container; no authorized target |
| Early traction | 🟡 | `/pilot` + `/v1/inquiries` intake live; no demo env on a public URL |

## 3. Requirement → implementation map (this cycle)

| Directive | Implementation | Status |
| --- | --- | --- |
| §2 tracker | this file | ✅ |
| §3 docs set | `docs/ARCHITECTURE.md`, `SYSTEM_DESIGN.md`, `DATABASE_DESIGN.md`, `API_REFERENCE.md`, `docs/SECURITY.md`, `OPERATIONS.md` | ✅ |
| §3 ADRs | `docs/adr/001–018` | ✅ |
| §4.1 Impeccable | `.claude/skills/impeccable`, hooks on (`/.impeccable`), doctor clean of actionable findings | ✅ |
| §4.2 Unslop | available in agent env; audit folded into kit-fidelity pass | ✅ |
| §5 Paper kit | audited + reconciled `5c2aac8` | ✅ |
| §7 fake/placeholder sweep | honest-copy pass done in kit reconciliation (demo stats labeled); staged-hypothesis card shows real fixture | ✅ |
| §12 repo professionalization | `.env.example`, issue templates, PR template, CI | ✅ this PR |
| §13 PR governance | this branch + PR + `docs/PR_REVIEW_LOG.md` | ✅ this PR |
| §16 traction | `/pilot` intake → `partner_inquiries`; demo script `docs/DEMO.md`; partner kit `scripts/partner_kit.sh` + `docs/PARTNER_KIT.md`; readiness audit `docs/DESIGN_PARTNER_READINESS.md` (6/10) | 🟡 needs public URL |

## 4. Open issues register

| # | Issue | Severity | Owner/Note |
| --- | --- | --- | --- |
| I-1 | ~~Token revocation list~~ | resolved | digest denylist + `POST /v1/auth/revocations` (ADR-018, migration 0003) |
| I-2 | Per-route token scopes | deferred w/ trigger | evaluated in ADR-018 — add when a third duty exists (e.g. read-only) |
| I-3 | ~~Migration advisory lock~~ | resolved | `pg_advisory_lock` on apply + rollback paths (`srv/migrate.py`) |
| I-4 | ~~Inquiry notifications~~ | resolved | `SUBVOCAL_INQUIRY_WEBHOOK` sink POSTs inquiry docs (ADR-018) |
| I-5 | ~~A11y audit pass~~ | resolved | console selects labeled, event log aria-live, focus/reduced-motion verified |
| I-6 | ~~Web perf budget~~ | resolved | measured: 103–107 kB first-load JS, under <200 kB budget |

## 5. External decisions needed (user)

1. Deploy target + credentials (any host; container is ready).
2. Monitoring/log sink selection.
3. ~~Branch protection on `main`~~ — **resolved**: repo went public
   this pass; protection live (PRs required, `test`+`web` checks,
   linear history, squash-only). ~~Actions billing~~ also resolved —
   public repos get free minutes; first green CI run caught and fixed
   a real cross-version float bug (`sum()` → `math.fsum`).
4. Public demo URL for early-traction evaluation.
