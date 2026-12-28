import type { Metadata } from "next";
import { SiteFooter, SiteHeader } from "@/components/Chrome";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What Subvocal collects, what it structurally cannot collect, and where the data lives.",
};

export default function Privacy() {
  return (
    <div className="site doc">
      <SiteHeader />
      <main className="site-main">
        <div className="wrap">
          <h1>Privacy</h1>
          <p className="dek">
            The short version: the system is built so the sensitive thing —
            raw signal, and any audio — cannot exist server-side.
          </p>

          <h2>What we do not collect</h2>
          <p>
            <strong>Audio.</strong> Subvocal has no microphone pipeline.
            Zero bytes of audio are captured, transmitted, or stored —
            this is a property of the capture contract, not a policy
            toggle.
          </p>
          <p>
            <strong>Raw EMG.</strong> Capture surfaces hash signal windows
            to <code>SignalRef</code> SHA-256 digests client-side. The
            service stores the hash, never the frames. Share pages expose
            neither.
          </p>

          <h2>What we do collect</h2>
          <ul>
            <li>
              <strong>Session metadata</strong> — tenant, device, wearer,
              environment, timestamps, channel specs.
            </li>
            <li>
              <strong>Decode results</strong> — hypotheses, metrics,
              confidence, rejection verdicts.
            </li>
            <li>
              <strong>Audit events</strong> — every write, hash-chained
              (actor, action, entity, timestamp — the event payload carries
              no signal content and no inquiry PII).
            </li>
            <li>
              <strong>Pilot inquiries</strong> — name, organization, email,
              interest, and your message, when you submit the form. Used
              only to schedule pilots; visible to admins; rate-limited at
              intake.
            </li>
          </ul>

          <h2>Sharing</h2>
          <p>
            Proof-of-decode pages are minted deliberately, per report, and
            are redacted by construction: metrics, decoder profile, and the
            chain attestation — no transcripts, no signal hashes, no wearer
            identity. Anyone holding the token can view; nobody can guess
            another report&apos;s token.
          </p>

          <h2>Your data is portable</h2>
          <p>
            The export surface emits every record your tenant owns in
            documented schema versions, and migrations run both directions.
            Leaving is a supported path, not a retention strategy.
          </p>

          <p className="muted">
            Questions about a specific deployment&apos;s data handling belong
            in your pilot agreement — <a href="/pilot">start there</a>.
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
