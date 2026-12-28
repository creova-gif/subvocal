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

const STATS = [
  { num: "0.93", lbl: "median decode confidence, factory env" },
  { num: "640ms", lbl: "window latency, electrode to intent" },
  { num: "4", lbl: "dry-contact channels, zero prep" },
  { num: "0", lbl: "bytes of audio recorded, ever" },
];

const CARDS = [
  {
    title: "Measured, not marketed",
    body:
      "Every committed intent carries a confidence score and an audit " +
      "hash. Rejections are logged, not hidden.",
  },
  {
    title: "Your signal stays yours",
    body:
      "Raw frames hash to SignalRefs at the capture surface — only " +
      "digests cross the wire. Production signal never trains a model " +
      "without recorded consent.",
  },
  {
    title: "Built for real floors",
    body:
      "95 dB line noise, gloved hands, surgical silence — the patch " +
      "works where voices can't.",
  },
];

export default function Landing() {
  return (
    <div className="site">
      <SiteHeader />
      <main className="site-main">
        <section className="hero">
          <div className="wrap">
            <h1>The voice you don&apos;t have to speak</h1>
            <p className="sub">
              A skin-worn patch reads the neuromuscular signature of
              intended speech and commits only what it can prove — on the
              factory floor, in the OR, in the field.
            </p>
            <div className="actions">
              <Link href="/pilot" className="btn primary">
                Request access
              </Link>
              <Link href="/product" className="btn ghost">
                See the proof of decode
              </Link>
            </div>
            <figure className="hero-trace" aria-label="One committed decode window">
              <BurstTrace bars={56} />
              <figcaption>
                CH-02 TEMPORALIS · ONE COMMITTED WINDOW, 640 MS
              </figcaption>
            </figure>
          </div>
        </section>

        <section className="proof-band" aria-label="Proof points">
          <div className="wrap">
            {STATS.map((s) => (
              <div className="stat" key={s.num}>
                <div className="num">{s.num}</div>
                <div className="lbl">{s.lbl}</div>
              </div>
            ))}
          </div>
          <p className="band-note">
            from the seeded demo session — recompute it yourself via{" "}
            <code>GET /v1/audit</code>
          </p>
        </section>

        <section className="sect">
          <div className="wrap">
            <div className="cards">
              {CARDS.map((c) => (
                <div className="card" key={c.title}>
                  <span className="burst mini" aria-hidden="true">
                    <i style={{ height: 4 }} />
                    <i style={{ height: 7 }} />
                    <i style={{ height: 12 }} />
                    <i style={{ height: 9 }} />
                    <i style={{ height: 5 }} />
                  </span>
                  <h3>{c.title}</h3>
                  <p>{c.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="manifesto">
          <div className="wrap">
            <blockquote>
              “It doesn&apos;t listen. It reads — and it tells you exactly
              how sure it is.”
            </blockquote>
            <div className="sig">
              — the standard every decode report is held to
            </div>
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
            <div className="actions">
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
