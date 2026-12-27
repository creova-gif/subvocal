# ADR-016: Partner-Verifiable Audit — Exportable Chain Slices

- **Status:** Accepted
- **Date:** 2026-12-27

## Context
The hash-chained audit log is the product's tamper-evidence moat,
but until now it was write-only from the outside: events were
recorded, digests chained, heads stored — and nothing let a
*partner* (customer compliance team, auditor, regulator) verify any
of it. The proof-of-decode page (ADR-009) exposes a single
attestation anchor; a partner wanting to check their own history
had no endpoint.

Redline shipped the parallel surface (`GET /v1/audit`) in its M2→M3
track. Subvocal needs it for the same reason and one more:
"show me the number" is literally the brand — a ledger you can't
independently re-walk is marketing, not evidence.

## Decision
- **`GET /v1/audit`** returns an `AuditVerify` doc: the request
  tenant's own events verbatim (`body()` + `digest`, so
  `prev_digest` links are included), the genesis constant, global
  chain length, the chain head (`seq`, `at`, `digest`), and the
  server's own `verified` re-walk verdict.
- **Digests are client-recomputable.** A partner sha256s each
  event's canonical body and walks `prev_digest` links — the server
  supplies raw material, not trust. Pinning `head.digest`
  externally notarizes the *entire* shared chain, including events
  the partner can't see.
- **Scope follows ADR-014.** Operators always get their own
  tenant's slice — a `?tenant=` param naming another tenant is
  ignored, not honored. Admin callers select a slice via
  `?tenant=` or omit it to receive the whole chain. Open mode keeps
  the same doc with `?tenant=` as a plain optional filter.
- **`GET /v1/reports`** joins the list surface — same tenant-
  filtered shape as `/v1/sessions` and `/v1/devices`, closing the
  gap where a report id was required to read anything.

## Consequences
- `tests/test_audit_api.py` pins the contract: doc shape +
  server verdict, per-tenant filtering (including the ignored
  foreign `?tenant=`), client-side digest recomputation per event,
  head advancing on writes, admin slice selection, 401 when auth
  is required, and open-mode filtering.
- Slices leak `prev_digest` of the event preceding the tenant's
  first event — a digest, not data; the same disclosure as the
  notarization anchor itself and necessary to prove linkage.
- **Deferred:** server-side notarization hooks (periodically
  anchoring the head to an external timestamping service), a
  `?since=` cursor for long chains, and a console audit panel —
  partners hit the API directly today.
