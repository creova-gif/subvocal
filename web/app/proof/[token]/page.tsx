import type { Metadata } from "next";
import Link from "next/link";
import type { ProofOfDecode } from "@/lib/schema";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

export const metadata: Metadata = {
  title: "Proof of decode — Subvocal",
  description:
    "A redacted, share-token-gated proof that a capture session was " +
    "decoded and committed — metrics and a hash-chain attestation, " +
    "never transcripts or signal hashes.",
};

function Redacted() {
  return <span className="redact" aria-label="withheld" />;
}

/**
 * Public proof-of-decode page (share-token gated — no login, no tenant
 * data). Server-rendered from the engine's /v1/share/{token}: the doc
 * is already redacted server-side — metrics, profile, and a chain
 * attestation anchor, never transcripts or signal hashes.
 */
export default async function ProofPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const res = await fetch(`${API}/v1/share/${encodeURIComponent(token)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    return (
      <main className="proof-page">
        <div className="proof-frame">
          <Mark />
          <p className="proof-eyebrow">proof of decode</p>
          <h1>Link unavailable</h1>
          <p className="proof-sub">
            {err.error ?? `this share link could not be resolved (${res.status})`}
          </p>
          <Link href="/" className="btn ghost">
            subvocal
          </Link>
        </div>
      </main>
    );
  }
  const doc = (await res.json()) as ProofOfDecode;
  return (
    <main className="proof-page">
      <div className="proof-frame">
        <Mark />
        <p className="proof-eyebrow">proof of decode</p>
        <h1>Report {doc.report_id}</h1>
        <p className="proof-sub">
          A capture session was decoded and committed under this tenant.
          Wearer and device identifiers are withheld; metrics are not.
        </p>

        <div className="proof-cards">
          <section className="p-card" aria-label="Redacted report">
            <header>redacted report</header>
            <dl>
              {doc.metrics.map((m) => (
                <div className="row" key={m.name}>
                  <dt>{m.name.replaceAll("_", " ")}</dt>
                  <dd>{m.value.toFixed(2)}</dd>
                </div>
              ))}
              <div className="row">
                <dt>profile</dt>
                <dd>{doc.decoder_profile}</dd>
              </div>
              <div className="row">
                <dt>wearer</dt>
                <dd>
                  <Redacted />
                </dd>
              </div>
              <div className="row">
                <dt>device</dt>
                <dd>
                  <Redacted />
                </dd>
              </div>
            </dl>
          </section>

          <section className="p-card dark" aria-label="Attestation">
            <header>attestation</header>
            {doc.attestation ? (
              <>
                <p className="digest">
                  {doc.attestation.digest.slice(0, 4)}…
                  {doc.attestation.digest.slice(-4)}
                </p>
                <p className="action">{doc.attestation.action}</p>
                <p className="chain">
                  seq {doc.attestation.seq} · sha256 chain
                </p>
                <hr />
                <p className="intact">
                  <span className="dot" aria-hidden="true" /> chain intact
                </p>
                <p className="note">
                  Anyone with the export can re-verify this anchor
                  independently.
                </p>
              </>
            ) : (
              <p className="note">
                No attestation anchor on this report — the decode predates
                chain anchoring or was produced on an unsigned deployment.
              </p>
            )}
          </section>
        </div>

        <p className="proof-foot">
          token-scoped link · revocable · no audio leaves the patch
        </p>
      </div>
    </main>
  );
}

function Mark() {
  return (
    <div className="proof-mark">
      <span className="burst" aria-hidden="true">
        <i style={{ height: 5 }} />
        <i style={{ height: 9 }} />
        <i style={{ height: 14 }} />
        <i style={{ height: 10 }} />
        <i style={{ height: 5 }} />
      </span>
      <span className="word">subvocal</span>
    </div>
  );
}
