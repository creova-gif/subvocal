# ISMS Scope Statement — Subvocal

Two scope options are on the table. The recommendation is **Option B**
for a stage-1 audit, with Option A as the honest end-state.

## Option A — Organization scope

**Boundary:** the whole venture — founder, AI-agent contributors, the
repo, its CI, the founder laptop, all suppliers (GitHub, PyPI, npm,
Docker Hub, future host), and all products built or planned.

- ✅ Simplest governance story: one policy set, one risk register.
- ✅ People/physical controls apply (or are justifiably N/A) once,
  org-wide.
- ❌ Larger audit surface: everything the org ever does inherits the
  ISMS. For a solo founder this is fine today but becomes drag as
  scope grows.
- ❌ Physical controls must be marked N/A at a premise level, which
  some auditors probe harder at org scope ("where does work happen?").

## Option B — Platform scope (recommended)

**Boundary:** *the Subvocal decode platform as operated for tenants* —
the `src/` engine, `srv/` API + stores, `ee/` commercial boundary,
`web/` surfaces, the Postgres system of record, the audit chain, and
the people/processes operating it (founder, AI agents, CI).

- ✅ Matches what a certification partner actually buys assurance
  about: "the platform handling my wearers' data."
- ✅ Most A.6/A.7 N/As are self-evident: the platform has no premises
  or staff; they don't pretend to.
- ✅ The audit trail boundary is already drawn in code — the
  hash-chained `audit_events` table *is* the ISMS record boundary.
- ❌ Founder-laptop hygiene sits *just outside* the boundary; it
  re-enters via A.5.19 supplier/endpoint duties anyway — covered
  there, honestly.

## In scope (Option B, concrete)

- Repositories: `creova-gif/subvocal` (sole).
- Systems: `srv/api.py` HTTP surface, `src/` engine + audit + export +
  schemas, `ee/` license/packs/calibration/training, `srv/store.py` +
  `srv/pgstore.py`, Postgres DB, `web/` Next.js surfaces, Docker image.
- Data: tenant records (devices, wearers, sessions, utterances,
  reports, calibration), `partner_inquiries` (PII), `audit_events`
  (integrity spine), revoked-token digests.
- Actors: founder (admin duty), tenant operators (operator duty),
  data subjects (wearers, inquiry submitters), suppliers (GitHub,
  PyPI, npm, Docker Hub, deploy host TBD).

## Out of scope

- The EMG capture patch itself (customer hardware, not our asset —
  its data enters scope at `signal_refs` hash intake).
- Partner-side systems consuming exports/share links.
- The founder laptop as an *asset* (its duties are covered under
  A.5.19/A.8.1 supplier-endpoint framing).

## Interfaces & dependencies

| Boundary crossing | Control point |
|---|---|
| Public internet → API | caller-token auth + rate-limited intake + TLS at terminator |
| Operator → tenant data | tenant pinning; 404-not-403 on foreign ids |
| Admin → platform data | admin role + every mutation on the chain |
| Platform → webhook sink | `SUBVOCAL_INQUIRY_WEBHOOK` egress, fire-and-forget |
| Supplier (GH/PyPI/npm) | locked manifests + dependabot + private repo |

## Review

Scope to be re-affirmed at each management review (draft §MR) and on
any material change: first employee, first production deploy, first
paid tenant.
