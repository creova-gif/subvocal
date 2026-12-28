import Link from "next/link";
import type { ProofOfDecode } from "@/lib/schema";

const API = process.env.SUBVOCAL_API_URL ?? "http://localhost:8321";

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
      <main className="console">
        <h1>Proof of decode</h1>
        <p className="hint">{err.error ?? `unavailable (${res.status})`}</p>
        <Link href="/console">← back to console</Link>
      </main>
    );
  }
  const doc = (await res.json()) as ProofOfDecode;
  return (
    <main className="console">
      <h1>Proof of decode</h1>
      <p className="hint">
        silent-speech decode · verified by subvocal · issued {doc.issued_at}
      </p>
      <table className="scores">
        <thead>
          <tr>
            <th>metric</th>
            <th>value</th>
          </tr>
        </thead>
        <tbody>
          {doc.metrics.map((m) => (
            <tr key={m.name}>
              <td>{m.name}</td>
              <td>{m.value.toFixed(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {doc.attestation && (
        <p className="hint">
          chain attestation — {doc.attestation.action} @ seq{" "}
          {doc.attestation.seq} · {doc.attestation.digest.slice(0, 24)}…
        </p>
      )}
      <p className="hint">
        report {doc.report_id} · {doc.decoder_profile} · model{" "}
        {doc.model_version} · {doc.result_tag} data
      </p>
      <Link href="/console">← back to console</Link>
    </main>
  );
}
