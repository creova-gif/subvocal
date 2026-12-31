# Partner kit — concierge onboarding runbook

How a design partner gets from zero to a working session loop in ~10
minutes. Onboarding is concierge-by-CLI by design for the pilot cohort
(≤3 partners): the vendor provisions, the partner receives a directory
they can `source` and run.

## What a partner receives

`partner-kit/<slug>/` produced by `scripts/partner_kit.sh`:

| file | contents |
|---|---|
| `credentials.env` | API URL, tenant/wearer/device ids, operator caller token, enterprise license — `chmod 600`, expires `--days` out |
| `QUICKSTART.md` | copy-paste curl walkthrough: health → open → close → decode → share → audit |

## Prerequisites (vendor side)

1. A deployed API with `SUBVOCAL_API_AUTH=required` — see
   `docs/DEPLOYMENT.md`. The prod guardrail refuses a non-loopback
   bind without auth, so a deployed instance is always token-gated.
2. `SUBVOCAL_API_SECRET` — the deployment's signing secret.
3. An admin caller token for provisioning calls:

   ```bash
   ADMIN_TOKEN=$(python -m srv.mint_caller \
     --actor "ops:$(whoami)" --role admin \
     --issued-at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
     --expires-at "<+90d ISO>" --secret "$SUBVOCAL_API_SECRET")
   ```

## Mint a kit

```bash
export SUBVOCAL_API="https://<api-host>"
export SUBVOCAL_API_SECRET="<deployment secret>"
export ADMIN_TOKEN="<from above>"

scripts/partner_kit.sh --tenant-slug acme --partner "Acme Mobility" --days 180
```

The script is idempotent on ids (`t-<slug>`, `w-<slug>-1`,
`d-<slug>-1`, `lex-bench-en-1`) — a re-run reports 409s and remints
fresh credentials. It registers the baseline English command lexicon
(`bench/en-baseline-commands`) so decode works immediately against
synthetic hypotheses.

## Hand off

Send the partner the `partner-kit/<slug>/` directory over a secure
channel (it contains bearer tokens — never email, never commit). Walk
them through `QUICKSTART.md` on a call; the whole loop is five curls.

## Partner-facing framing (be explicit)

The kit exercises the **provenance platform** — sessions, signal-hash
refs, lexicon-scored reports, shareable proofs, hash-chained audit.
Decode consumes *caller-supplied* hypotheses; the partner brings their
own decoder output. Vendor-side EMG decode is pilot-stage and is not
in the kit. See `docs/DESIGN_PARTNER_READINESS.md` for the full audit.

## Rotate / revoke

- Rotate: re-run the script — new token + license, same tenant.
- Revoke a leaked token: `POST /v1/auth/revocations` (admin) with the
  presented token — see `docs/API_REFERENCE.md`.

## Offboard a partner

```bash
curl -X DELETE "$SUBVOCAL_API/v1/tenants/<tenant-id>" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Full cascade: sessions, reports, wearers, devices, revocations —
`tenant.offboarded` lands on the audit chain, which is preserved by
construction. Run `GET /v1/export?tenant=<id>` first if the partner
wants their data; the export is a verifiable bundle.
