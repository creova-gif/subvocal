# Threat Model — Subvocal — Ultra-Low-Power Silent-Speech EMG Wearable Interface (`subvocal`)

- Zero unauthorized customer data reuse for model training.
- Open, portable exports for all customer records.
- Strict tenant/device isolation and zero hardcoded secrets.
- Deterministic verification gates on high-stakes actions.

## Actors & trust boundaries

| Actor | Duty | Boundary crossed |
|---|---|---|
| Founder / platform | `admin` | mints callers, offboards tenants, reads everything |
| Tenant operator | `operator` | pinned to own tenant; foreign ids → 404 |
| Wearer / data subject | — | data enters via device enrollment; erasure via `DELETE /v1/wearers/{id}` |
| Inquiry submitter | — | unauthenticated intake (rate-limited); PII erasable |
| Suppliers | — | GitHub, PyPI, npm, Docker Hub, deploy host (TBD), webhook sink |

## Assets

- `audit_events` hash chain — the integrity spine; never deleted.
- Tenant data: devices, wearers, sessions, utterances, reports,
  calibration rounds.
- `partner_inquiries` — the only non-tenant PII store.
- Secrets: `SUBVOCAL_API_SECRET`, license key, DSN — env-only.
- Caller-token revocation digests (SHA-256 — a table dump carries
  nothing replayable).

## Controls (executable — `tests/test_threat_model.py`)

| Threat | Control | Enforcement |
|---|---|---|
| `src` logic leaks into `ee/` (commercial boundary) | import ban | `test_src_never_imports_ee`, `test_src_never_references_ee_paths` |
| Hardcoded secret / private key committed | literal scan | `test_no_secret_literals_or_private_keys`, `test_test_secret_is_documented_and_not_a_deployment_key` |
| Raw biosignal persisted | hash-only `signal_refs` | `test_no_raw_biosignal_persists`, `test_raw_signal_ref_requires_hash` |
| Cross-tenant data exposure | tenant pinning + foreign-id rejection | `test_export_contains_one_tenant_only`, `test_foreign_record_rejected`, `test_cross_tenant_session_rejected` |
| Export tampering | per-record SHA-256 + manifest | `test_tampered_export_detected` |
| Unauthorized training-data reuse | consent-scoped `ee/training.py` gate | threat-model suite + e2e |

## Residual threats (accepted / external)

| Threat | Posture |
|---|---|
| Founder-laptop compromise (sole endpoint) | R-07 in `compliance/RISK_REGISTER.md`; verify FileVault; rotate + revoke on loss |
| Webhook sink failure (inquiry loss) | Fire-and-forget by design; `GET /v1/inquiries` polling fallback (ADR-018) |
| Single-node outage | Accepted pre-revenue (R-05); DR runbook documented |
| Audit chain forgery via DB-level rewrite | Chain detects post-hoc; does not prevent a DBA rewriting history — accepted, note in register |

See `docs/compliance/RISK_REGISTER.md` for L×I scoring and
`docs/compliance/EVIDENCE_INDEX.md` for the auditor-facing mapping.
