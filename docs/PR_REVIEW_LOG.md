# PR review log — subvocal

Register per directive §13.6. Every substantial PR lands here with
status, reviewer, checks, blockers, outcome.

| PR | Branch | Scope | Checks | Reviewer | Status | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| — | `5c2aac8` (direct to main, pre-governance) | Paper-kit fidelity reconciliation: exact tokens + Archivo/JetBrains Mono; landing→06a, console→04a, proof→04d; fixture-404 fix | 192 tests, ruff, mypy, tsc, build | self | merged | on main |
| #1 | `chore/master-directive-completion` | Docs set (ARCHITECTURE/SYSTEM_DESIGN/DATABASE_DESIGN/API_REFERENCE/OPERATIONS/SECURITY), tracker, .env.example, issue templates, PR log, impeccable install | local gates green; GH Actions blocked — account billing | self-checklist | **merged** `4b03b30` | owner authorized merge |
| #2 | `feat/quality-release-pass` | Migration `pg_advisory_lock` (I-3), console a11y labels + live region (I-5), perf budget measured (I-6), SECURITY.md rate-limit correction | 193 tests, ruff, mypy, tsc, build — local green; Actions billing-blocked | self-checklist | **merged** | owner authorized |
| #3 | `feat/auth-deferred-items` | Token revocation denylist (I-1 → ADR-018, migration 0003), inquiry webhook sink (I-4), per-route scopes evaluated+deferred (I-2) | 200 tests, ruff, mypy — local green; Actions billing-blocked | self-checklist | **merged** | owner authorized |
| #4 | `chore/ci-pg-and-release` | Release packaging: CHANGELOG entries for PRs #1–3, cut `[0.1.0]` dated 2026-12-28 (first tagged release — 0.1.0 was never released), review-log + tracker sync | docs-only; gates unchanged (200 tests green locally) | self-checklist | **merged** | owner authorized |

## Review checklist applied to each PR

- [ ] Complete diff read, not just files list
- [ ] Auth/authorization paths touched → scoped enforcement verified
- [ ] Wire-contract changes → `src/schemas` + web contract tests in sync
- [ ] Persistence changes → paired migration, expand-contract honored
- [ ] No secrets/keys/local paths committed
- [ ] Claims in docs match verified behavior (no inflated gates)
- [ ] CI green: pytest, ruff, mypy (CI scope), tsc, next build

## Governance notes

Solo-maintainer repo, private. Approvals are convention, not
enforced branch protection — flagged to owner as external decision
(tracker §5). Self-review follows the checklist; nothing merges
without the checklist passing.
| #6 | `feat/cycle5-openapi-obs` | `GET /v1/metrics` admin counters (monitoring-sink surface), `docs/openapi.yaml` OpenAPI 3.1 spec, dependabot config, branch-protection blocker recorded | 203 tests, ruff, mypy — local green; Actions billing-blocked | self-checklist | merged `4394bab` | shipped |
| #7 | `feat/iso27001-readiness` | ISO 27001 readiness: `docs/compliance/` six-doc suite (SoA 93 controls: 28✅/39◐/8○/18N/A), offboard+erasure+export routes (`tenant.offboarded`/`wearer.erased`/`inquiry.erased`/`tenant.exported`), THREAT_MODEL expanded | 211 tests, ruff, mypy — local green; Actions billing-blocked | self-checklist | open | awaiting review |
