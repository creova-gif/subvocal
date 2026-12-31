# API reference — subvocal

Base: `http://<host>:8321`. Wire docs are JSON validated by
`src/schemas.from_dict` — errors are `400` with the field path.

## Auth

`SUBVOCAL_API_AUTH=required` → every non-public route needs
`Authorization: Bearer <caller-token>` (mint via
`python3 -m srv.mint_caller --actor ... --role {admin,operator}
--tenant <id> --issued-at ... --expires-at ... --secret ...`).
The token is the actor — `X-Actor` is ignored once auth is on.

**Public routes:** `GET /healthz`, `GET /v1/share/{token}`,
`POST /v1/inquiries`.

`X-License: <license-token>` also accepted for license-gated POSTs
(mint via `python3 -m srv.mint_license`).

## Route table

| Method + path | Auth | Purpose |
| --- | --- | --- |
| `GET /healthz` | public | liveness + `audit_head` digest |
| `POST /v1/tenants` | admin | provision tenant `{record, at}` |
| `GET /v1/tenants` | admin | list tenants |
| `POST /v1/wearers` | operator (tenant-scoped) | provision wearer |
| `GET /v1/wearers?tenant=` | caller-scoped | list wearers |
| `POST /v1/devices` | operator | enroll device |
| `GET /v1/devices` | caller-scoped | list devices |
| `POST /v1/lexicons` | admin | write command lexicon version |
| `GET /v1/lexicons` | any caller | platform assets — all callers |
| `POST /v1/sessions` | operator | open capture session |
| `GET /v1/sessions` | caller-scoped | list sessions |
| `GET /v1/sessions/{id}` | resource-scoped | session detail |
| `POST /v1/sessions/{id}/close` | resource-scoped | attach `signal_refs`, end session |
| `POST /v1/sessions/{id}/decode` | resource-scoped | decode → `DecodeReport` (201) |
| `GET /v1/reports` | caller-scoped | list reports |
| `GET /v1/reports/{id}` | resource-scoped | report detail |
| `POST /v1/reports/{id}/share` | resource-scoped + license | mint share token → `{"token": ...}` |
| `GET /v1/share/{token}` | public | proof-of-decode doc (redacted) |
| `GET /v1/audit?tenant=` | caller-scoped | chain head + `verified` flag |
| `POST /v1/inquiries` | public | partner intake → `{"id", "at"}` |
| `GET /v1/inquiries` | admin | list inquiries |
| `POST /v1/auth/revocations` | admin | revoke a caller token `{token, reason?, at?}` → digest |
| `GET /v1/auth/revocations` | admin | list revocations (digests only) |
| `GET /v1/metrics` | admin | uptime + request/method/status-class/domain counters (monitoring-sink surface) |
| `GET /v1/export?tenant=` | caller-scoped | canonical ExportBundle (manifest + per-record checksums); operator pinned, admin names tenant |
| `DELETE /v1/tenants/{id}` | admin | full offboard cascade — all tenant rows; audit chain kept; `tenant.offboarded` |
| `DELETE /v1/wearers/{id}` | tenant-scoped | data-subject erasure — wearer + session subtree; `wearer.erased` |
| `DELETE /v1/inquiries/{id}` | admin | intake-PII erasure; `inquiry.erased` |
| `GET /v1/calibration?wearer=&tag=` | resource-scoped + license | calibration report |
| `POST /v1/calibration/rounds` | resource-scoped + license | record calibration round |
| `POST /v1/packs/install` | admin + license | install language pack |

## Common bodies

**Provision** (`tenants`/`wearers`/`devices`/`lexicons`):
```json
{"record": { ...wire record per src/schemas... }, "at": "<iso8601>"}
```

**Session open** — flat body: `tenant_id`, `device_id`,
`wearer_id`, `environment`, `channels` (channel-spec array),
`started_at`.

**Session close**: `{"signal_refs": [{ordinal, start_ms, end_ms,
signal_hash, channel_count}], "ended_at": "<iso8601>"}`.

**Decode**: `{"decoder_profile": "baseline_en_commands",
"lexicon": "<library_key or lexicon id>", "now": "<iso8601>"}` →
`DecodeReport` (hypotheses with confidence, metrics with evidence).

**Share**: `{"license": "<license token>"}` (or `X-License`
header) → `201 {"token": "<share-token>"}` — use at
`/proof/{token}`.

## Errors

`400` schema/validation · `401` missing/bad token · `403`
cross-tenant scope · `404` unknown (also cross-tenant — no
existence oracle) · `409` state conflicts (e.g. closed session).

## Versioning

`/v1/` prefix is the contract. Web client parity is tested
(`tests/test_web_contract.py`) — the TS contract in `web/lib/`
mirrors `src/schemas.py` so a schema change breaks tests, not
deploys.

## Clients

A typed Python client is generated from `docs/openapi.yaml` into
`clients/python/` (openapi-python-client; `httpx2` + `attrs`).
Regenerate after spec changes:

```bash
uvx openapi-python-client generate \
  --path docs/openapi.yaml --output-path clients/python --overwrite
```
