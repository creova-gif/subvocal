# System design — subvocal

The reasoning layer behind `docs/ARCHITECTURE.md`. Alternatives
considered live in the ADRs; this doc explains the load-bearing
choices as a system.

## Requirements that shape the design

| Requirement | Consequence |
| --- | --- |
| Decodes must be independently verifiable | Deterministic engine + hash-chained audit + share tokens |
| EMG is sensitive biosignal | Never persist raw signal — hash references only |
| Pilot stage, small team | One process, stdlib-first, no framework tax |
| Enterprise buyers audit posture | Offline tokens, threat-modeled ee boundary, export portability |
| Must evolve to real ML decoders | Decoder-profile seam; lexicon baseline is a profile, not the engine |

## Consistency model

- **Single-writer store semantics.** `srv.pgstore` serializes
  mutations through Postgres transactions; the audit chain makes
  ordering observable (`seq` + `prev_digest` → `digest`).
- **Entity-then-event.** Each mutation writes its domain row and
  its audit event in one transaction — no dual-write window.
- **Boot-time verification.** Rehydration replays tables into the
  engine and recomputes the chain; `GET /healthz` exposes
  `audit_head` so liveness doubles as an integrity signal.

## Failure handling

| Failure | Behavior |
| --- | --- |
| Malformed wire doc | `SchemaError` → 400 with field path; nothing persists |
| Unknown entity | 404; cross-tenant lookup also 404 (no existence oracle) |
| Missing license/secret | 400 on gated routes; deny-by-default |
| Bad/expired caller token | 401/403 depending on scope (`_resource_scoped` → 403) |
| Corrupt persisted state or broken chain | **boot fails** — deliberate; repair path is restore + replay |
| API down | Web BFF proxies surface errors; static pages still render |

## Auth model (ADR-014)

- HMAC tokens over `kind="caller"` payloads; verified offline,
  nothing to sync. `SUBVOCAL_API_SECRET` signs caller, license, and
  share tokens.
- Opt-in via `SUBVOCAL_API_AUTH=required`. Public by design:
  `GET /healthz`, `GET /v1/share/{token}`, `POST /v1/inquiries`.
- Roles: `admin` (platform, cross-tenant) / `operator` (scoped to
  `tenant_id`). Enforcement: `_admin_only`, `_scoped`,
  `_resource_scoped`, `_tenant_filter`.
- Revocation: digest-keyed denylist — `POST /v1/auth/revocations`
  kills a live token on demand (ADR-018).
- Known limit (tracked): coarse roles — no per-route scopes; trigger
  is a third duty (ADR-018).

## ee boundary (ADR-005)

Licensed surfaces — calibration rounds, pack installs — gate on
`require_feature(Feature.X, token)` verified offline from
`SUBVOCAL_LICENSE_KEY` / `X-License`. The engine doesn't know
licenses exist; the service layer enforces. This keeps `src/`
auditable and the moat (proprietary lexicons + calibration data) at
the edge where buyers evaluate it.

## Web tier (ADR-011)

- Static marketing pages ship no client secrets.
- `/console` is a live instrument: server components fetch via the
  BFF; the operator token lives only in `SUBVOCAL_API_TOKEN` on the
  web process.
- `/proof/[token]` renders the public share payload — redacted
  report + attestation — exactly what a partner recomputes.
- Wire contract parity is enforced by `tests/test_web_contract.py`:
  the TS types in `web/lib/` mirror `src/schemas.py`.

## What was deliberately not built

- **No queue/worker tier** — decode latency is sub-second on the
  baseline; a broker adds a failure domain without a requirement.
- **No microservices** — the engine is the boundary; splitting it
  would weaken the determinism proof, not strengthen scale.
- **No external auth provider** — offline HMAC tokens fit the
  operator-console deployment model; OIDC is an integration option
  if a buyer's IdP becomes a requirement.
- **No raw-signal store** — a hard threat-model decision, not a gap.
