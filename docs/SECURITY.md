# Security — subvocal

Operational security posture. `SECURITY.md` (root) is the
vulnerability-reporting policy; `docs/THREAT_MODEL.md` is the
attacker model. This doc is what runs and what it guarantees.

## Trust boundaries

1. **Browser ↔ web tier** — no secrets client-side; the operator
   token lives only in `SUBVOCAL_API_TOKEN` on the web process.
2. **Web/API ↔ engine** — every wire doc re-validated through
   `src/schemas`; the engine enforces tenant isolation itself.
3. **Engine ↔ EMG payload** — raw biosignal never crosses into
   persistence; `signal_refs` carry hashes only.
4. **`src/` ↔ `ee/`** — licensed features enforced at the service
   edge; the core never depends on ee.

## Authentication & authorization

- Caller tokens: HMAC-signed, offline-verified, expiry-bound
  (ADR-014). Roles `admin` | `operator`; operators carry
  `tenant_id` scope.
- License tokens: HMAC over feature sets (`ee/license.py`) —
  gate calibration, packs, share minting.
- Share tokens: single-report, redacted payload — public by
  design, carry no tenant-identifying data.
- Enforcement points: `_admin_only`, `_scoped`,
  `_resource_scoped`, `_tenant_filter` in `srv/api.py`; cross-tenant
  reads return 404, not 403-with-hint (no existence oracle).

## Audit & integrity

- Every mutation appends a hash-chained `audit_events` row
  (`prev_digest` → `digest`), tenant-indexed.
- Boot re-verifies the whole chain; `GET /v1/audit` exposes
  `verified` per tenant slice. A `false` is page-worthy.
- Share pages expose digest + seq so partners recompute
  independently (ADR-016).

## Secrets

- One signing secret: `SUBVOCAL_API_SECRET` (caller + license +
  share tokens). Env-only; `mint_*` tools read env, never files.
- `.env` is gitignored; `.env.example` carries names only.
- Nothing secret ships in `web/` bundles — token injection is
  server-side in `app/api/` route handlers.

## Known residual items (tracked, not hidden)

| Item | Mitigation today | Ref |
| --- | --- | --- |
| ~~No token revocation list~~ | resolved — digest denylist `POST /v1/auth/revocations` | ADR-018, I-1 |
| Coarse roles (no per-route scopes) | admin/operator split covers current surface; trigger for scopes = a third duty | ADR-018, I-2 |
| ~~No inquiry notification~~ | resolved — `SUBVOCAL_INQUIRY_WEBHOOK` sink (ADR-018) | ADR-017, I-4 |
| ~~No offboard/erasure path~~ | resolved — `DELETE /v1/{tenants,wearers,inquiries}/{id}` + `GET /v1/export`; audit chain kept | ISO pass |
| Retention schedule | none codified — erasure is on-demand, not scheduled | compliance/POLICIES (draft) |
| Public intake abuse | sliding-window limiter (`INQUIRY_MAX_PER_SOURCE`/`INQUIRY_WINDOW_S` → 429); no distributed lock | ADR-017 |
| ~~Migration concurrency~~ | resolved — `pg_advisory_lock` wraps apply + rollback in `srv/migrate.py` | ADR-012, I-3 |

## Dependency posture

API path is stdlib-only; `psycopg` is the single optional
dependency (PG path). Web is Next.js (locked). CI runs the full
test battery + `benchmarks.verify` byte-exact reproduction on a
container stage.
