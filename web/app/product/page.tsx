import type { Metadata } from "next";
import Link from "next/link";
import { SiteFooter, SiteHeader } from "@/components/Chrome";

export const metadata: Metadata = {
  title: "Product",
  description:
    "How Subvocal turns subvocal EMG into verifiable commands — the " +
    "pipeline, the threat controls, and the deployment shape.",
};

export default function Product() {
  return (
    <div className="site doc">
      <SiteHeader />
      <main className="site-main">
        <div className="wrap">
          <h1>Product</h1>
          <p className="dek">
            What Subvocal is, how a session actually flows, and the controls
            that keep raw signal and tenant data from ever becoming your
            liability.
          </p>

          <h2>What it does</h2>
          <p>
            Subvocal is the provenance platform for silent-speech decode.
            Surface EMG — the electrical signature of the muscles that form
            speech before it becomes sound — is the target modality: a patch
            at the jaw and throat captures intent for environments where
            speaking is impossible, unsafe, or simply a bad idea.
          </p>
          <p>
            What ships today is the verifiable loop around decode: sessions,
            signal-hash capture contracts, lexicon-scored reports, shareable
            proofs, and a hash-chained audit. Decode consumes hypotheses
            supplied by the client&apos;s own decoder — bring your model
            output, the platform scores and attests it. The vendor EMG
            decode pipeline is pilot-stage R&amp;D and is not part of the
            shipped surface.
          </p>
          <p>
            The product is an instrument, not an assistant. It answers a
            narrow question honestly: <em>did this wearer intend a
            command, and which one?</em> When the signal isn&apos;t there it
            rejects the window instead of guessing.
          </p>

          <h2>The session loop</h2>
          <table>
            <thead>
              <tr>
                <th>step</th>
                <th>route</th>
                <th>what happens</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>open</td>
                <td><code>POST /v1/sessions</code></td>
                <td>
                  A session binds tenant + device + wearer + environment.
                  Org rows must already exist — unknown wearers refuse
                  cleanly.
                </td>
              </tr>
              <tr>
                <td>close</td>
                <td><code>POST /v1/sessions/&#123;id&#125;/close</code></td>
                <td>
                  The client submits SignalRefs — SHA-256 hashes of signal
                  windows. Raw EMG never crosses the wire.
                </td>
              </tr>
              <tr>
                <td>decode</td>
                <td><code>POST /v1/sessions/&#123;id&#125;/decode</code></td>
                <td>
                  Hypotheses are scored against a registered command
                  lexicon. The report carries metrics and a confidence —
                  or a rejection.
                </td>
              </tr>
              <tr>
                <td>prove</td>
                <td><code>GET /v1/share/&#123;token&#125;</code></td>
                <td>
                  A share token mints a redacted proof: metrics, decoder
                  profile, chain attestation. Public, token-scoped, no
                  transcripts.
                </td>
              </tr>
            </tbody>
          </table>

          <h2>Threat controls</h2>
          <ul>
            <li>
              <strong>Zero audio egress.</strong> Only{" "}
              <code>SignalRef</code> hashes leave the capture surface. There
              is no audio artifact to breach.
            </li>
            <li>
              <strong>Tenant isolation.</strong> Caller tokens scope every
              route — operators see their own tenant, admins span. Foreign
              ids return 404, foreign tenants return 403.
            </li>
            <li>
              <strong>Redacted sharing.</strong> Proof pages carry metrics
              and attestation only; signal hashes and transcripts are
              excluded by construction.
            </li>
            <li>
              <strong>Honest rejection.</strong> Confidence below threshold
              is reported as a rejection — the system does not decorate
              misses into answers.
            </li>
          </ul>

          <h2>The audit chain</h2>
          <p>
            Every write — provisioning, sessions, decodes, pack installs,
            inquiries — appends an event to a SHA-256 hash chain.{" "}
            <code>GET /v1/audit</code> returns a caller-scoped slice with
            digests and links intact so a partner can re-walk the hashes
            independently. The chain head is a notarizable anchor: pin it
            externally and the whole log binds.
          </p>

          <h2>Deployment shape</h2>
          <p>
            One Python service (<code>srv</code>, stdlib HTTP) on a pluggable
            store — in-memory for dev, Postgres for the floor — plus this
            Next.js console/site that fronts it. Migrations run forward and
            backward; the schema ledger is drift-checked on every boot.
          </p>
          <pre>
            <code>{`python -m srv.migrate --dsn $SUBVOCAL_DSN
python -m srv.run_pg --dsn $SUBVOCAL_DSN --init-db --seed \\
  --port 8321 --auth
SUBVOCAL_API_TOKEN=<operator-token> npm run dev`}</code>
          </pre>

          <div className="callout">
            Two things are pilot dependencies: live EMG ingest (the sensor
            stream) and the vendor decode model itself. Everything around
            them — the capture contract, hypothesis scoring, audit chain,
            and proof surface — is implemented and tested end to end.
          </div>

          <p className="muted">
            Want the full route table and request shapes?{" "}
            <Link href="/docs">Read the docs →</Link>
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
