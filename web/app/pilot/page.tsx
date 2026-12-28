import type { Metadata } from "next";
import { SiteFooter, SiteHeader } from "@/components/Chrome";
import PilotForm from "./PilotForm";

export const metadata: Metadata = {
  title: "Request a pilot",
  description:
    "A Subvocal pilot: four EMG patches, a seeded environment, a decode " +
    "report your team can verify, and an honest answer either way.",
};

const INCLUDES = [
  {
    head: "Four EMG patches",
    body: "The capture hardware, fitted per wearer, with placement and hygiene guidance.",
  },
  {
    head: "A seeded environment",
    body: "Your own tenant, wearers, and devices provisioned — the console you saw on the front page, running your data.",
  },
  {
    head: "A verifiable decode report",
    body: "Every session produces metrics and a chain attestation. Your engineers get /v1/audit access to recompute it themselves.",
  },
  {
    head: "An honest verdict",
    body: "If the signal isn't there on your floor, the report says that — with the numbers, not a nicer story.",
  },
];

export default function Pilot() {
  return (
    <div className="site doc">
      <SiteHeader />
      <main className="site-main">
        <div className="wrap" style={{ maxWidth: "64rem" }}>
          <h1>Run a pilot.</h1>
          <p className="dek">
            A pilot answers one question: does silent intent decode reliably
            on <em>your</em> floor, with <em>your</em> wearers, at{" "}
            <em>your</em> noise floor? We&apos;d rather find out than claim
            it.
          </p>
          <div className="pilot-grid">
            <div>
              <h2 style={{ marginTop: 0 }}>What a pilot includes</h2>
              <ul className="pilot-list">
                {INCLUDES.map((i) => (
                  <li key={i.head}>
                    <span className="tick" aria-hidden="true">
                      ▸
                    </span>
                    <span>
                      <strong>{i.head}</strong>
                      <span>{i.body}</span>
                    </span>
                  </li>
                ))}
              </ul>
              <h2>How it runs</h2>
              <p>
                Two weeks of instrumented shifts: wearers run their normal
                rounds with the patch, sessions decode against the command
                set your workflow actually uses, and at the end you get the
                decode report — metrics, rejections, and the audit chain —
                plus proof pages you can circulate internally.
              </p>
              <p className="muted">
                Pilots are currently scheduled by hand. If the fit is right
                we provision your tenant the same week.
              </p>
            </div>
            <PilotForm />
          </div>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
