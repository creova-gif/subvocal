# Design-Partner Readiness Audit — Subvocal

Date: 2026-12-30. Method: verified against code, live smoke tests,
CI runs, and the docs as they exist — not intent. Every claim below
cites what was actually executed.

## Verdict

**Score: 6 / 10 — conditional go.**

Ready for design partners who would evaluate the *platform* —
verifiable decode provenance, tenant ops, audit chain, export/erasure,
integration surface — under concierge onboarding. **Not** ready for
partners who expect to evaluate the silent-speech decode claim on real
signals: the product ships no EMG decoder and has zero real captures.

## What a design partner is evaluating here

Two distinct partner motions, honestly separated:

1. **Platform/integration partner** — "I want verifiable decode
   provenance + tenant ops + compliance surface for my own stack."
   → The repo serves this well today (see what works).
2. **Technology partner** — "Show me silent speech actually working."
   → The repo does **not** serve this. `POST /v1/sessions/{id}/decode`
   takes `hypotheses` (transcript + confidence) produced by *the
   caller's* front-end decoder — `src/engine.py` classifies first
   tokens and builds the report around them. No DSP, no model, no
   EMG pipeline ships. README's research numbers are cited papers,
   not product metrics — the in-repo eval is `n_cases=4,
   n_utterances=10`, synthetic-tagged (verified `evals/report.json`).

## What actually works (verified live or in tests)

- **Full product loop**: provision tenant/wearer → enroll device →
  open session → close → decode → report → share/proof page.
  `tests/test_e2e.py` + `docs/DEMO.md` walkthrough.
- **Live smoke this session**: memory-mode API boots (`srv.api`),
  `/healthz` 200, `POST /v1/inquiries` 201, `GET /v1/export`
  correctly 400s without tenant, open-mode confirmed on
  `/v1/sessions`.
- **Partner-verifiable audit**: hash-chained events, client-side
  digest recomputation tested (`test_audit_api.py`), share pages
  render redacted `ProofOfDecode`.
- **Data rights**: tenant offboard cascade, wearer/inquiry erasure,
  full export with checksums — all HTTP-reachable, all audited.
- **Compliance surface**: ISO 27001 suite — SoA 93 controls with
  cited evidence, risk register, policies (unsigned).
- **Quality**: 211 tests + 69 subtests green locally **and** in CI
  (first green CI this week — public repo unblocked Actions).
  CI already caught one real bug (cross-version float `sum`).
- **Integration surface**: `docs/openapi.yaml` (full route table),
  inquiry webhook, canonical export bundle, TS↔Python wire contract
  pinned by tests.
- **Web surfaces**: marketing site, `/console` field console,
  `/pilot` inquiry form (live BFF → `POST /v1/inquiries`),
  `/proof/[token]` — a11y + perf audits done in prior cycles.

## What is incomplete

| Gap | Evidence | Severity for partners |
|---|---|---|
| **No hosted environment** | Railway trial expired; nothing deployed anywhere | **Blocker** — partners can't touch it without local setup |
| **No in-box decoder** | `decode()` consumes caller-supplied `hypotheses`; baseline is a first-token table (`src/engine.py:71-82`) | **Blocker** for tech-eval partners; fine for platform partners who BYO decoder |
| **Credentials are vendor-minted** | `srv.mint_caller`/`srv.mint_license` are CLIs; no self-serve provisioning, no partner portal | High friction — acceptable for ≤3 concierge pilots, blocks anything beyond |
| **Zero real captures** | Corpus is `benchmarks/corpus.py` synthetic; `result_tag` enforced; M3 field gate unearned | **Blocker** for any efficacy claim; partners must bring hardware/data |
| **Auth defaults OFF** | Verified live: bare `srv.api`/`run_pg` serves all routes unauthenticated; `SUBVOCAL_API_AUTH=required` is opt-in | High — a careless deploy is wide open; docs cover it but there's no guardrail |
| **No SDK/client** | OpenAPI exists; no generated client, no Postman collection, no partner quickstart | Medium — partners hand-roll HTTP |
| **MemoryStore only persistence-free path** | Docs steer to Postgres; memory mode loses everything on restart | Low (documented) |
| **No monitoring sink / scheduled backups** | `/v1/metrics` ready, nothing scrapes; `pg_dump` documented, nothing scheduled | Medium — ops immaturity a partner would notice |
| **No seed/demo path on API boot for partners** | `--seed` exists for `run_pg` but partner eval needs the whole mint-token→seed→console chain run by us | Medium |

> **Update (follow-up PR):** the auth-defaults, SDK, monitoring-docs,
> and seed-path rows are closed — the API now refuses an exposed bind
> without auth (`--allow-open` to override), a typed Python client is
> generated into `clients/python/`, the monitoring + backup runbook is
> in `docs/DEPLOYMENT.md`, and `scripts/partner_kit.sh` automates the
> whole provision→mint→quickstart chain. What remains open: no hosted
> environment, no in-box decoder, no real captures, vendor-minted
> credentials.

## What would prevent adoption (critical blockers, ordered)

1. **Nothing is deployed.** A design partner evaluates what they can
   reach. Today: `git clone` + Postgres + token minting + two
   processes. That's an engineer's afternoon, not a partner demo.
   → Unblock Railway plan or pick another host; deploy `api` + `web`
   per `docs/DEPLOYMENT.md` §Railway.
2. **The headline claim is unimplemented in-box.** "Silent-speech
   EMG decode" is the pitch; the shipped decoder is a first-token
   classifier over caller-supplied transcripts. For a platform sale
   this is fine and honest (provenance, not prediction). For a tech
   sale it's fatal if not said upfront.
   → Decide the partner pitch: *provenance platform* (honest, ready)
   vs *decode tech* (needs an actual model/DSP integrated).
3. **Zero field data.** Every number in the repo is synthetic.
   Partners know the difference; the M3 gate correctly refuses to
   claim otherwise.
   → First real capture session is the single highest-value
   artifact the product lacks.
4. **Onboarding is concierge-by-CLI.** No hosted signup, no
   self-serve keys.
   → For the first 1–3 partners this is acceptable — but the partner
   kit (minted creds + seeded tenant + quickstart doc) must be a
   packaged artifact, not an improvised afternoon.
5. **Auth off by default.** Verified: a bare boot serves the full
   route table unauthenticated.
   → Add a prod guardrail (refuse non-localhost bind without
   `SUBVOCAL_API_AUTH=required`) — cheap, prevents the obvious
   incident during a partner eval.

## Prioritized actions to become design-partner ready

| # | Action | Unblocks | Effort | Status |
|---|---|---|---|---|
| 1 | Deploy to Railway (or Render/Fly) with seeded demo tenant | Everything — no evaluation without a URL | Small (prep done; needs plan) | ⛔ blocked — Railway trial expired (account-side) |
| 2 | Build the **partner kit**: seeded tenant + minted operator token + demo license + one-page `PARTNER_QUICKSTART.md` (API base, creds, 5-step loop, OpenAPI link) | Onboarding | Small | ✅ `scripts/partner_kit.sh` + `docs/PARTNER_KIT.md` |
| 3 | Write the **honest pitch section** — provenance platform vs decode tech — into `/product` + partner emails | Partner expectation mismatch | Small | ✅ `/product` reframed; fabricated hero stats replaced with verifiables |
| 4 | Prod guardrail: refuse `--host 0.0.0.0` without auth unless `--allow-open` is explicit | Deployment footgun | Small | ✅ `guard_bind_safety` + `--allow-open`/`SUBVOCAL_ALLOW_OPEN` on both entrypoints |
| 5 | Wire a monitoring sink to `GET /v1/metrics` + scheduled `pg_dump` | Ops credibility | Small–med | ◐ runbook written (scrape cadence + dump schedule); the sink itself is provision-side |
| 6 | Generate a Python client from `docs/openapi.yaml` (or hand-write a thin `subvocal-client`) | Integration friction | Medium | ✅ `clients/python/` — generated via openapi-python-client 0.30.0 |
| 7 | One real EMG capture → signal_refs → decode → proof page, end to end | The actual product claim | Large (hardware) | ⛔ external — needs capture hardware |

## Bottom line

Ship the platform story now: "verifiable decode provenance +
tenant-safe ops + data rights, ISO-ready" — it's real, tested, and
auditable. Do **not** let a design partner think they're evaluating
decode accuracy — they can't, nothing ships that does it. The gap
between the two is the entire risk of the first partner meeting.
