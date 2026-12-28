import type { Metadata } from "next";
import { SiteFooter, SiteHeader } from "@/components/Chrome";

export const metadata: Metadata = {
  title: "Terms",
  description: "Terms of use for the Subvocal service, console, and proof pages.",
};

export default function Terms() {
  return (
    <div className="site doc">
      <SiteHeader />
      <main className="site-main">
        <div className="wrap">
          <h1>Terms</h1>
          <p className="dek">
            The service terms, stated plainly. Pilot engagements may carry a
            separate signed agreement that supersedes where they conflict.
          </p>

          <h2>The service</h2>
          <p>
            Subvocal provides silent-speech EMG decode sessions, decode
            reports, calibration, proof-of-decode pages, and a
            partner-verifiable audit trail. Decode output is a measurement
            of intent likelihood — it is not a transcription service and
            must not be used as evidence of spoken speech.
          </p>

          <h2>Acceptable use</h2>
          <ul>
            <li>
              Wearers must consent to instrumentation. Deploying a patch on
              a person without their knowledge violates these terms.
            </li>
            <li>
              Do not use decode output as sole grounds for disciplinary,
              clinical, or legal action against a wearer.
            </li>
            <li>
              Caller tokens and share tokens are credentials — do not
              publish them, embed them in client code, or transfer them
              outside your organization.
            </li>
            <li>
              Do not probe foreign tenant boundaries. Scoping is enforced
              (403/404); attempts to enumerate other tenants are grounds
              for suspension.
            </li>
          </ul>

          <h2>Proof pages</h2>
          <p>
            A share token is a disclosure decision: anyone holding it can
            view the redacted proof. Mint one only for reports you intend to
            disclose. Tokens are unforgeable but unrevocable — expiry is
            their only bound.
          </p>

          <h2>No warranty of decode</h2>
          <p>
            The system rejects ambiguous signal rather than guessing, but a
            decode is still a statistical artifact. Metrics and confidence
            are reported honestly; fitness for any safety-critical decision
            remains your evaluation to make — which is exactly what the
            audit chain is for.
          </p>

          <h2>Availability</h2>
          <p>
            Pilot-phase software: no availability warranty is made on this
            site or a self-hosted deployment. Pilot agreements set their
            own service terms.
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
