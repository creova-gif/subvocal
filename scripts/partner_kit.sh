#!/usr/bin/env bash
# partner_kit.sh — mint a complete design-partner onboarding kit.
#
# Provisions a tenant + wearer + demo device + baseline lexicon on a
# deployed API, mints a tenant-scoped operator token and an enterprise
# license, then writes an out/<slug>/ directory the partner can be
# handed directly: credentials.env + a QUICKSTART.md walkthrough.
#
# Requires (env):
#   SUBVOCAL_API         base URL of the deployed API, e.g. https://api.example
#   SUBVOCAL_API_SECRET  signing secret — must match the API's
#   ADMIN_TOKEN          an admin caller token (mint with srv.mint_caller --role admin)
#
# Usage:
#   scripts/partner_kit.sh --tenant-slug acme --partner "Acme Mobility" \
#       [--days 180] [--out ./partner-kit/acme]
#
# Teardown:  DELETE /v1/tenants/<tenant-id> (admin) — full cascade,
# audit chain preserved. See docs/PARTNER_KIT.md.
set -euo pipefail

SLUG=""
PARTNER=""
DAYS=180
OUT=""
API="${SUBVOCAL_API:-}"
SECRET="${SUBVOCAL_API_SECRET:-}"
ADMIN="${ADMIN_TOKEN:-}"

usage() { sed -n '2,20p' "$0"; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --tenant-slug) SLUG="$2"; shift 2 ;;
    --partner)     PARTNER="$2"; shift 2 ;;
    --days)        DAYS="$2"; shift 2 ;;
    --out)         OUT="$2"; shift 2 ;;
    *) usage ;;
  esac
done

[ -n "$SLUG" ]    || { echo "error: --tenant-slug required"; usage; }
[ -n "$PARTNER" ] || { echo "error: --partner required"; usage; }
[ -n "$API" ]     || { echo "error: SUBVOCAL_API not set"; exit 1; }
[ -n "$SECRET" ]  || { echo "error: SUBVOCAL_API_SECRET not set"; exit 1; }
[ -n "$ADMIN" ]   || { echo "error: ADMIN_TOKEN not set"; exit 1; }

case "$SLUG" in
  *[!a-z0-9-]*) echo "error: --tenant-slug must be [a-z0-9-]+"; exit 1 ;;
esac

OUT="${OUT:-./partner-kit/$SLUG}"
TID="t-$SLUG"
WID="w-$SLUG-1"
DID="d-$SLUG-1"

NOW="$(python3 -c 'from datetime import datetime, UTC; print(datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))')"
EXP="$(python3 -c "from datetime import datetime, UTC, timedelta; print((datetime.now(UTC)+timedelta(days=$DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ'))")"

post() { # post <path> <json> — tolerate 409 (idempotent re-runs)
  local code
  code=$(curl -s -o /tmp/pk_resp.json -w '%{http_code}' \
    -X POST "$API$1" -H 'Content-Type: application/json' \
    -H "Authorization: Bearer $ADMIN" -d "$2")
  if [ "$code" != "201" ] && [ "$code" != "409" ]; then
    echo "error: POST $1 -> $code"; cat /tmp/pk_resp.json; exit 1
  fi
  echo "  POST $1 -> $code"
}

echo "== provisioning tenant $TID on $API"
post /v1/tenants "$(cat <<JSON
{"record": {"type": "Tenant", "id": "$TID", "slug": "$SLUG",
  "display_name": "$PARTNER", "created_at": "$NOW"}, "at": "$NOW"}
JSON
)"
post /v1/wearers "$(cat <<JSON
{"record": {"type": "Wearer", "id": "$WID", "tenant_id": "$TID",
  "external_ref": "demo-$SLUG-1", "display_name": "$PARTNER Demo Wearer"},
 "at": "$NOW"}
JSON
)"
post /v1/devices "$(cat <<JSON
{"record": {"type": "Device", "id": "$DID", "tenant_id": "$TID",
  "serial": "SV-DEMO-$SLUG-0001", "hardware_rev": "p4",
  "firmware_version": "1.2.0", "site_label": "partner demo kit",
  "enrolled_at": "$NOW"}, "at": "$NOW"}
JSON
)"

echo "== registering baseline command lexicon (platform asset)"
post /v1/lexicons "$(cat <<JSON
{"record": {"type": "CommandLexicon", "id": "lex-bench-en-1",
  "library_key": "bench/en-baseline-commands", "version": 1,
  "language": "en", "decoder_profile": "baseline_en_commands",
  "commands": ["acknowledge alert", "confirm reading", "status report",
    "repeat last", "go to bay 7", "open checklist", "emergency",
    "dictate note"],
  "result_tag": "synthetic"}, "at": "$NOW"}
JSON
)"

echo "== minting credentials (valid $DAYS days)"
OP_TOKEN="$(python3 -m srv.mint_caller \
  --actor "partner:$SLUG" --role operator --tenant "$TID" \
  --issued-at "$NOW" --expires-at "$EXP" --secret "$SECRET")"
LICENSE="$(python3 -m srv.mint_license \
  --licensee "$PARTNER" --tier enterprise \
  --issued-at "$NOW" --expires-at "$EXP" --secret "$SECRET")"

mkdir -p "$OUT"
chmod 700 "$OUT"

cat > "$OUT/credentials.env" <<EOF
# Subvocal partner credentials — $PARTNER ($TID)
# Minted $NOW, expires $EXP. Handle like a password; rotate via revoke.
export SUBVOCAL_API="$API"
export SUBVOCAL_TENANT_ID="$TID"
export SUBVOCAL_WEARER_ID="$WID"
export SUBVOCAL_DEVICE_ID="$DID"
export SUBVOCAL_LEXICON_ID="lex-bench-en-1"
export SUBVOCAL_OPERATOR_TOKEN="$OP_TOKEN"
export SUBVOCAL_LICENSE="$LICENSE"
EOF
chmod 600 "$OUT/credentials.env"

cat > "$OUT/QUICKSTART.md" <<'QUICK'
# Subvocal partner quickstart

`source credentials.env` first — it exports your tenant, ids, and tokens.

A session is the unit of work: open → close (submit signal-hash refs —
raw EMG never crosses the wire) → decode (submit your decoder's
hypotheses) → share (a public, redacted proof).

## 1. health

```bash
curl -s "$SUBVOCAL_API/healthz"
```

## 2. open a session

```bash
SID=$(curl -s -X POST "$SUBVOCAL_API/v1/sessions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SUBVOCAL_OPERATOR_TOKEN" \
  -d "{
    \"tenant_id\": \"$SUBVOCAL_TENANT_ID\",
    \"device_id\": \"$SUBVOCAL_DEVICE_ID\",
    \"wearer_id\": \"$SUBVOCAL_WEARER_ID\",
    \"environment\": \"factory\",
    \"channels\": [
      {\"site\": \"masseter_l\",  \"gain\": 32.0, \"sample_rate_hz\": 1000},
      {\"site\": \"masseter_r\",  \"gain\": 32.0, \"sample_rate_hz\": 1000},
      {\"site\": \"suprahyoid\",  \"gain\": 24.0, \"sample_rate_hz\": 1000}
    ],
    \"started_at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"
  }" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "$SID"
```

## 3. close it with signal refs (hashes, never raw signal)

```bash
curl -s -X POST "$SUBVOCAL_API/v1/sessions/$SID/close" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SUBVOCAL_OPERATOR_TOKEN" \
  -d '{
    "signal_refs": [{
      "window": {"start_ms": 0, "end_ms": 4200},
      "signal_hash": "'"$(echo -n demo | shasum -a 256 | cut -d' ' -f1)"'",
      "channel_count": 3
    }],
    "ended_at": "'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'"
  }'
```

## 4. decode — submit your decoder's hypotheses

The platform scores them against the registered command lexicon and
returns a report with metrics + a confidence — or an honest rejection.

```bash
RID=$(curl -s -X POST "$SUBVOCAL_API/v1/sessions/$SID/decode" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SUBVOCAL_OPERATOR_TOKEN" \
  -d "{
    \"decoder_profile\": \"baseline_en_commands\",
    \"model_version\": \"partner-eval-0\",
    \"lexicon_id\": \"$SUBVOCAL_LEXICON_ID\",
    \"hypotheses\": [
      {\"window_start_ms\": 0, \"window_end_ms\": 1400,
       \"transcript\": \"acknowledge alert\", \"confidence\": 0.9},
      {\"window_start_ms\": 1400, \"window_end_ms\": 2800,
       \"transcript\": \"status report\", \"confidence\": 0.85}
    ],
    \"created_at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"result_tag\": \"pilot\"
  }" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "$RID"
```

## 5. mint a share token → public proof-of-decode

```bash
TOKEN=$(curl -s -X POST "$SUBVOCAL_API/v1/reports/$RID/share" \
  -H "Authorization: Bearer $SUBVOCAL_OPERATOR_TOKEN" \
  -H "X-License: $SUBVOCAL_LICENSE" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s "$SUBVOCAL_API/v1/share/$TOKEN" | python3 -m json.tool
```

The proof doc carries metrics, decoder profile, and the audit-chain
attestation — no transcripts, no signal hashes. Anyone with the token
can re-walk the chain.

## 6. your audit slice

```bash
curl -s "$SUBVOCAL_API/v1/audit" \
  -H "Authorization: Bearer $SUBVOCAL_OPERATOR_TOKEN" | python3 -m json.tool
```

Every event is hash-chained; `prev_digest` links let you verify the
sequence independently.

## What this is (and is not)

This kit exercises the **provenance platform**: sessions, signal-hash
refs, lexicon-scored decode reports, shareable proofs, and the audit
chain. Decode consumes *your* decoder's hypotheses — bring your own
model output. The vendor's EMG decode pipeline is pilot-stage and is
not part of this kit.
QUICK

cat <<DONE

partner kit written to $OUT/
  credentials.env   (chmod 600 — handle like a password)
  QUICKSTART.md     (10-minute walkthrough)

tenant:  $TID   wearer: $WID   device: $DID
creds:   operator token + enterprise license, expire $EXP
teardown: DELETE $API/v1/tenants/$TID (admin, full cascade)
DONE
