# Demo workflow — subvocal

A repeatable end-to-end walkthrough for customer demonstrations.
Every step runs against the real stack — no mock data.

## 0. Bring the stack up

```bash
# Postgres (schema + demo seed: tenant, wearer, patch, lexicon)
python3 -m srv.run_pg --init-db --seed \
  --dsn "$SUBVOCAL_DSN" --port 8321 \
  --secret "$SUBVOCAL_API_SECRET" --require-auth

# Mint an operator token for the demo tenant (printed once — save it)
python3 -m srv.mint_caller --actor ops:demo --role operator \
  --tenant demo-tenant --issued-at <ISO> --expires-at <ISO> \
  --secret "$SUBVOCAL_API_SECRET"

# Web (site + console + proof pages)
cd web
SUBVOCAL_API_URL=http://localhost:8321 \
SUBVOCAL_API_TOKEN=<operator-token> \
SUBVOCAL_DEMO_LICENSE=<license from srv/mint_license.py> \
npm run dev          # or: npm run build && node .next/standalone/server.js
```

## 1. Marketing site (30 seconds)

- `/` — the claim: silent intent decoded from EMG, no microphone,
  with the burst-trace rendering of what a capture looks like.
- `/product` — the session loop and the threat controls.
- `/docs` — enough to run the service and drive the loop.
- `/pilot` — what a pilot includes; the inquiry form is live.

Narration: *"Every decode ships with proof you can recompute —
the site only claims what the API can show."*

## 2. Field console (the loop)

`/console` → **NEW CAPTURE SESSION**:

1. **open session** — tenant/wearer selects are fed by the API
   (provisioned rows, not hardcoded). Session opens `capturing`
   with the 4-channel jaw/throat layout.
2. **close (3 windows)** — the browser hashes raw EMG windows to
   `SignalRef` SHA-256s via WebCrypto and submits only the hashes.
   Raw frames never leave the client.
3. **decode** — hypotheses score against the registered lexicon → a
   `DecodeReport` with metrics, confidence, and a `result_tag`.
4. **share report** — mints a license-gated share token →
   `/proof/<token>` renders the public, redacted `ProofOfDecode`:
   metrics, decoder profile, chain attestation. No transcripts, no
   signal, no wearer identity.

The Sessions table shows the real audit head + registered lexicons;
reports restore on refresh (re-share without re-decoding).

## 3. Partner verification

```bash
TOKEN="Authorization: Bearer <operator-token>"

# The tenant's own audit slice — every digest is recomputable
curl -s -H "$TOKEN" http://localhost:8321/v1/audit | python3 -m json.tool
#   → events verbatim, genesis, chain_length, head, verified: true
#   sha256 each event's canonical body and walk prev_digest — the
#   proof doesn't require trusting the server's `verified` flag.

# Tenant-scoped reads
curl -s -H "$TOKEN" http://localhost:8321/v1/reports
curl -s -H "$TOKEN" http://localhost:8321/v1/sessions
```

## 4. The funnel (what a pilot sees)

- Partner submits `/pilot` → `POST /v1/inquiries` (public,
  rate-limited 8/10min per source IP).
- An `inquiry.received` audit event lands — kind, timestamp, no PII.
- Admin reads the roster: `GET /v1/inquiries` (admin token).

## 5. What to say about honesty

- Reports carry `synthetic | laboratory | pilot | production` tags —
  demo data is tagged, never oversold.
- Zero bytes of audio exist anywhere — there is no microphone
  pipeline; `SignalRef` hashes are all that cross the wire.
- `GET /v1/audit` is verifiable without trusting us; the head digest
  is a notarizable anchor for the whole shared chain.
