# ADR-017: Commercial Surface — Marketing Site, Pilot Funnel, Partner Inquiries

- **Status:** Accepted
- **Date:** 2026-12-28

## Context
The M2→M3 track hardened every surface a *deployed* partner touches
— provisioning, auth, migrations, verifiable audit — but the
product had no public face at all. `web/` served only the field
console at `/`: no explanation of what Subvocal is, no path for a
design partner to raise a hand, no docs a pilot evaluator could
read without cloning the repo. Commercial readiness (release
Gate E) was the largest remaining gap.

Two constraints shaped the work. First, honesty: the brand claim is
"proof you can recompute" — the site must describe only what the
code actually does, with no invented testimonials, metrics, or
certifications. Second, the inquiry intake is a *public* write on
an otherwise authenticated API, so it needs the same abuse posture
as every other endpoint.

## Decision
- **`PartnerInquiry` joins the record model** (`src/schemas.py`,
  `InquiryKind` enum) and the Store port
  (`put_inquiry`/`list_inquiries` on both backends), persisted via
  migration `0002_partner_inquiries`. Inquiries are records like
  everything else — portable, exported, in the schema parity test.
- **`POST /v1/inquiries` is public by design.** It joins `/healthz`
  and `GET /v1/share/{token}` on the auth-exception list — a
  partner evaluating the product can't hold a token yet. Guardrails
  are per-source-IP rate limiting (`INQUIRY_WINDOW_S=600`,
  `INQUIRY_MAX_PER_SOURCE=8`), field validation, and an
  `inquiry.received` audit event that carries **no PII** — the
  audit chain records that an inquiry landed, not who sent it.
- **`GET /v1/inquiries` is admin-only.** The roster of interested
  partners is operator data, not operator-visible data.
- **The site is a Read-mode layer over the same app.** Landing
  `/` (hero + authored `BurstTrace` SVG — the EMG burst signature,
  rendered not described — plus proof band, feature set, and the
  honest-verdict framing), `/product` (session loop + threat
  controls), `/docs` (run-it + drive-the-loop instructions that
  mirror the actual CLIs), `/pilot` (what a pilot includes + the
  inquiry form), `/privacy` + `/terms` (what the system provably
  cannot collect), `sitemap` + `robots`. The console moves to
  `/console`; the public proof page keeps its URL.
- **`POST /api/pilot`** is a BFF route like every other — it
  forwards to `/v1/inquiries` server-side so the public form never
  talks to the API directly and picks up `SUBVOCAL_API_TOKEN`
  injection when the deployment runs with auth on.
- **PRODUCT.md + DESIGN.md** at repo root record the product truth
  and the Paper-kit visual world (light bone site palette + night
  console palette, token system in `globals.css`) so later work
  doesn't re-derive it.

## Consequences
- `tests/test_inquiries.py` pins the wire contract: valid submit →
  201 + audited event, rate-limit 429, validation 400, admin-only
  read, no-PII in the audit event body. `test_db_schema.py`
  TABLE_MAP covers `partner_inquiries`.
- The console now restores decode reports on refresh via
  `GET /v1/reports` (new `/api/reports` BFF route) — a decoded
  session can be re-shared after reload instead of requiring a
  repeat decode.
- **Deferred:** inquiry intake is rate-limited but not
  CAPTCHA'd — a determined spammer rotates IPs; an email/webhook
  notification on `inquiry.received` doesn't exist yet (admins poll
  `GET /v1/inquiries`); the `/docs` page mirrors commands as prose,
  not an interactive API reference.
- Marketing claims are bounded by the threat model: "zero bytes of
  audio" is a property of the capture contract, stated as such —
  no compliance certifications are claimed.
