import type { Metadata } from "next";
import Link from "next/link";
import { SiteFooter, SiteHeader } from "@/components/Chrome";

export const metadata: Metadata = {
  title: "Docs",
  description:
    "Run the Subvocal service, drive the capture-decode-prove loop, and " +
    "read the decision record.",
};

const ROUTES: [string, string, string][] = [
  ["GET", "/healthz", "liveness + audit head — public"],
  ["POST", "/v1/inquiries", "public intake — the one unauthenticated write"],
  ["GET", "/v1/inquiries", "admin only"],
  ["POST", "/v1/tenants", "provision tenant — admin"],
  ["GET", "/v1/tenants", "tenant roster — admin"],
  ["POST", "/v1/wearers", "provision wearer — tenant-scoped"],
  ["GET", "/v1/wearers?tenant=", "wearer roster — tenant-scoped"],
  ["POST", "/v1/devices", "enroll patch — tenant-scoped"],
  ["GET", "/v1/devices", "device list — scoped"],
  ["POST", "/v1/lexicons", "register command lexicon — admin"],
  ["GET", "/v1/lexicons", "lexicons — any caller"],
  ["POST", "/v1/sessions", "open capture session"],
  ["GET", "/v1/sessions", "session list — scoped"],
  ["GET", "/v1/sessions/{id}", "session record — scoped, 404 cross-tenant"],
  ["POST", "/v1/sessions/{id}/close", "submit SignalRef windows"],
  ["POST", "/v1/sessions/{id}/decode", "run the decode"],
  ["GET", "/v1/reports", "report list — scoped"],
  ["GET", "/v1/reports/{id}", "report — scoped"],
  ["POST", "/v1/reports/{id}/share", "mint a proof token"],
  ["GET", "/v1/share/{token}", "redacted proof — public"],
  ["GET", "/v1/calibration?wearer&tag", "calibration report — scoped"],
  ["GET", "/v1/audit?tenant=", "verifiable audit slice — scoped"],
];

const ADRS: [string, string][] = [
  ["001", "ground rules and scope"],
  ["002", "day-1 schemas and portable exports"],
  ["003", "engine and audit trail"],
  ["004", "benchmarks and held-out evals"],
  ["005", "ee boundary and threat controls"],
  ["006", "postgres persistence layout"],
  ["007", "service layer — stdlib API"],
  ["008", "restart durability / rehydration"],
  ["009", "proof-of-decode share pages"],
  ["010", "calibration pipeline"],
  ["011", "field console (this web app)"],
  ["012", "ordered SQL migrations"],
  ["013", "org provisioning and existence checks"],
  ["014", "caller auth tokens"],
  ["015", "down migrations and expand-contract"],
  ["016", "partner-verifiable audit"],
  ["017", "public surface: site, docs, inquiry intake"],
];

export default function Docs() {
  return (
    <div className="site doc">
      <SiteHeader />
      <main className="site-main">
        <div className="wrap">
          <h1>Docs</h1>
          <p className="dek">
            Enough to run the service, drive the loop, and check the
            decisions. Everything here matches the code — the contract tests
            make sure of it.
          </p>

          <h2>Run it</h2>
          <pre>
            <code>{`# postgres (schema, seed, auth)
python -m srv.migrate --dsn $SUBVOCAL_DSN
python -m srv.run_pg --dsn $SUBVOCAL_DSN \\
  --init-db --seed --port 8321 --auth

# caller tokens (operator is tenant-bound)
python -m srv.mint_caller --actor ops:demo \\
  --role operator --tenant demo-tenant \\
  --expires-at 2030-01-01T00:00:00Z \\
  --secret $SUBVOCAL_API_SECRET

# the console
cd web && npm install
SUBVOCAL_API_TOKEN=<token> npm run dev`}</code>
          </pre>

          <h2>Drive the loop</h2>
          <p>
            Open a session against a provisioned tenant/wearer/device, close
            it with hashed windows, decode against a lexicon, then mint a
            share token and hand the proof page to a partner.
          </p>
          <pre>
            <code>{`curl -X POST $API/v1/sessions \\
  -H "Authorization: Bearer $TOKEN" \\
  -d '{"record": {…}, "at": "<iso8601>"}'

curl -X POST $API/v1/sessions/$SID/close -H "Authorization: Bearer $TOKEN" \\
  -d '{"signal_refs": […], "at": "<iso8601>"}'

curl -X POST $API/v1/sessions/$SID/decode -H "Authorization: Bearer $TOKEN" \\
  -d '{"decoder_profile": "baseline_en_commands", …}'

curl -X POST $API/v1/reports/$RID/share -H "Authorization: Bearer $TOKEN" \\
  -d '{"license": "<license-token>"}'`}</code>
          </pre>

          <h2>Refusal posture</h2>
          <div className="callout">
            <code>401</code> — missing/invalid bearer token ·{" "}
            <code>403</code> — caller asserts a tenant it cannot act on ·{" "}
            <code>404</code> — id-addressed foreign-tenant resource
            (existence is not revealed) · lists are silently filtered.
          </div>

          <h2>Route table</h2>
          <table>
            <thead>
              <tr>
                <th>method</th>
                <th>route</th>
                <th>scope</th>
              </tr>
            </thead>
            <tbody>
              {ROUTES.map(([m, r, s]) => (
                <tr key={`${m} ${r}`}>
                  <td>{m}</td>
                  <td><code>{r}</code></td>
                  <td>{s}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2>Decision record</h2>
          <p>
            Seventeen ADRs in <code>docs/adr/</code> carry the reasoning —
            every architectural commitment in this product is one of these:
          </p>
          <table>
            <tbody>
              {ADRS.map(([n, t]) => (
                <tr key={n}>
                  <td className="mono">ADR-{n}</td>
                  <td>{t}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <p className="muted">
            The TS↔Python wire contract is pinned by{" "}
            <code>tests/test_web_contract.py</code> — if the docs above
            drifted, CI would already be red.{" "}
            <Link href="/product">← product overview</Link>
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
