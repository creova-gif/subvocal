import type { Metadata } from "next";
import Link from "next/link";
import { BurstTrace } from "@/components/BurstTrace";
import { SiteFooter, SiteHeader } from "@/components/Chrome";

export const metadata: Metadata = {
  title: "Subvocal — the voice you don't have to speak",
  description:
    "Silent-speech EMG decode with verifiable proof. Zero audio captured, " +
    "hash-chained audit trail, honest rejection when the signal isn't there.",
};

const CHANNELS = [
  { site: "CH-01 · masseter_l", noise: true },
  { site: "CH-02 · masseter_r", noise: false },
  { site: "CH-03 · temporalis", noise: true },
  { site: "CH-04 · suprahyoid", noise: false },
];

export default function Landing() {
  return (
    <div className="site">
      <SiteHeader />
      <main className="site-main">
        <section className="hero">
          <div className="wrap">
            <h1>The voice you don&apos;t have to speak.</h1>
            <p className="sub">
              Subvocal reads the EMG at the jaw and throat and decodes silent
              intent into commands — on a factory floor, in a quiet ward, in
              the field. No microphone. No audio. Every decode comes with
              proof you can recompute yourself.
            </p>
            <div className="actions">
              <Link href="/pilot" className="btn primary">
                request a pilot
              </Link>
              <Link href="/product" className="btn ghost">
                how it works
              </Link>
            </div>

            <div className="instrument" aria-label="Example capture session">
              <div className="bar-top">
                <span>session cap-7f31 · field_ops</span>
                <span className="live">capturing</span>
              </div>
              {CHANNELS.map((c) => (
                <div className="chan" key={c.site}>
                  <span className="site-label">{c.site}</span>
                  <BurstTrace bars={64} noise={c.noise} />
                </div>
              ))}
              <div className="bar-bottom">
                <span>decode landed · QUERY · conf 0.93 · 640ms window</span>
                <span className="hit">4 channels · 0 bytes audio</span>
              </div>
            </div>
          </div>
        </section>

        <section className="proof-band" aria-label="Proof points">
          <div className="wrap">
            <div className="stat">
              <div className="num">0 B</div>
              <div className="lbl">of audio ever leaves the patch</div>
            </div>
            <div className="stat">
              <div className="num">SHA-256</div>
              <div className="lbl">chained audit trail, every event</div>
            </div>
            <div className="stat">
              <div className="num">4-ch</div>
              <div className="lbl">EMG patch, field-deployable</div>
            </div>
            <div className="stat">
              <div className="num">0.55</div>
              <div className="lbl">confidence floor — below it, we say so</div>
            </div>
          </div>
        </section>

        <section className="sect">
          <div className="wrap">
            <h2>Sense, hash, decode, prove.</h2>
            <p className="lead">
              Four stages, one invariant: raw signal never leaves the capture
              surface. What travels is a hash; what lands is a command; what
              persists is a chain anyone can verify.
            </p>
            <div className="pipeline">
              <div className="step">
                <div className="verb">sense</div>
                <h3>Surface EMG</h3>
                <p>
                  A four-electrode patch reads the muscles that shape speech
                  before it becomes sound — masseter, temporalis, suprahyoid,
                  platysma.
                </p>
              </div>
              <div className="step">
                <div className="verb">hash</div>
                <h3>Signal windows</h3>
                <p>
                  Windows are hashed to SignalRefs on the device. The API
                  stores hashes — there is no raw signal to leak, subpoena,
                  or regret.
                </p>
              </div>
              <div className="step">
                <div className="verb">decode</div>
                <h3>Honest answers</h3>
                <p>
                  The decoder emits a command with a confidence, or it
                  rejects. Below threshold it says so — a rejected window is
                  a measurement, not a guess.
                </p>
              </div>
              <div className="step">
                <div className="verb">prove</div>
                <h3>Chain of record</h3>
                <p>
                  Every event appends to a SHA-256 hash chain. Share a decode
                  as a redacted proof page; partners recompute the chain
                  themselves.
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="sect">
          <div className="wrap">
            <h2>Built to be checked, not trusted.</h2>
            <p className="lead">
              The whole product is organized around verification — the claim
              is only as good as what a skeptic can confirm without our help.
            </p>
            <div className="trio">
              <div className="feat">
                <h3>Proof of decode</h3>
                <p>
                  Mint a share link for any report and hand it to a partner.
                  They get metrics, the decoder profile, and a chain
                  attestation — never transcripts, never signal hashes.
                </p>
                <div className="tagline">
                  redacted by construction · token-scoped
                </div>
              </div>
              <div className="feat">
                <h3>Partner-verifiable audit</h3>
                <p>
                  <code>GET /v1/audit</code> returns a tenant&apos;s events
                  with their digests and links. Re-walk the chain client-side;
                  pin the head externally and the whole log is notarized.
                </p>
                <div className="tagline">
                  independent verification · notarizable head
                </div>
              </div>
              <div className="feat">
                <h3>Field console</h3>
                <p>
                  Open, close, decode, share — the whole loop in one
                  instrument panel. Tenant-scoped callers, hash-only capture,
                  restart-durable.
                </p>
                <div className="tagline">
                  <Link href="/console">open the console →</Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="manifesto">
          <div className="wrap">
            <blockquote>
              “Every decode we hand a partner is one they can recompute.
              That isn&apos;t a feature — it&apos;s the contract.”
            </blockquote>
            <div className="sig">— the subvocal operating principle</div>
          </div>
        </section>

        <section className="cta-strip">
          <div className="wrap">
            <h2>Run a pilot on your floor.</h2>
            <p>
              A pilot kit is four patches, a seeded environment, and a
              decode report your team can verify. We measure what the
              signal gives us — and say so when it gives us nothing.
            </p>
            <div className="actions" style={{ display: "flex", gap: "0.75rem" }}>
              <Link href="/pilot" className="btn primary">
                request a pilot
              </Link>
              <Link href="/docs" className="btn ghost">
                read the docs
              </Link>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
