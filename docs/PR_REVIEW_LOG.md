# PR review log — subvocal

Register per directive §13.6. Every substantial PR lands here with
status, reviewer, checks, blockers, outcome.

| PR | Branch | Scope | Checks | Reviewer | Status | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| — | `5c2aac8` (direct to main, pre-governance) | Paper-kit fidelity reconciliation: exact tokens + Archivo/JetBrains Mono; landing→06a, console→04a, proof→04d; fixture-404 fix | 192 tests, ruff, mypy, tsc, build | self | merged | on main |
| #1 | `chore/master-directive-completion` | Docs set (ARCHITECTURE/SYSTEM_DESIGN/DATABASE_DESIGN/API_REFERENCE/OPERATIONS/SECURITY), tracker, .env.example, issue templates, PR log, impeccable install | local gates green; **GH Actions blocked — account billing failed** (affects `main` too) | self-checklist | open | awaiting owner: billing fix + merge auth |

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
