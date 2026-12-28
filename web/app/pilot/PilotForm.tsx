"use client";

import { useState } from "react";
import type { InquiryKind } from "@/lib/schema";

const INTERESTS: { value: InquiryKind; label: string }[] = [
  { value: "pilot", label: "floor pilot" },
  { value: "partnership", label: "partnership" },
  { value: "evaluation", label: "evaluation / audit" },
  { value: "other", label: "something else" },
];

type Status =
  | { kind: "idle" }
  | { kind: "busy" }
  | { kind: "ok"; id: string }
  | { kind: "err"; message: string };

export default function PilotForm() {
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    setStatus({ kind: "busy" });
    try {
      const res = await fetch("/api/pilot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: String(data.get("name") ?? ""),
          organization: String(data.get("organization") ?? ""),
          email: String(data.get("email") ?? ""),
          interest: String(data.get("interest") ?? "other"),
          message: String(data.get("message") ?? ""),
        }),
      });
      const payload = await res.json();
      if (!res.ok) {
        setStatus({
          kind: "err",
          message: String(payload.error ?? `rejected (${res.status})`),
        });
        return;
      }
      form.reset();
      setStatus({ kind: "ok", id: String(payload.id) });
    } catch (err) {
      setStatus({ kind: "err", message: String(err) });
    }
  }

  return (
    <form className="inquiry" onSubmit={submit}>
      <h2>Tell us about the floor.</h2>
      <p className="why">
        Environment, shift pattern, how many wearers — the specifics decide
        whether the signal is there. We&apos;d rather learn that in a pilot
        than promise it in a pitch.
      </p>
      <label className="field">
        <span>name *</span>
        <input name="name" required maxLength={320} autoComplete="name" />
      </label>
      <label className="field">
        <span>organization</span>
        <input name="organization" maxLength={320} autoComplete="organization" />
      </label>
      <label className="field">
        <span>work email *</span>
        <input
          name="email"
          type="email"
          required
          maxLength={320}
          autoComplete="email"
        />
      </label>
      <label className="field">
        <span>interest</span>
        <select name="interest" defaultValue="pilot">
          {INTERESTS.map((i) => (
            <option key={i.value} value={i.value}>
              {i.label}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span>the environment *</span>
        <textarea
          name="message"
          required
          maxLength={5000}
          placeholder="Where would the patches work? Noise floor, shift pattern, wearer count, what a decode would need to trigger."
        />
      </label>
      <button type="submit" disabled={status.kind === "busy"}>
        {status.kind === "busy" ? "sending…" : "request a pilot"}
      </button>
      {status.kind === "ok" && (
        <p className="form-status ok" role="status">
          Received — inquiry {status.id}. We reply within two working days
          with an honest read on fit.
        </p>
      )}
      {status.kind === "err" && (
        <p className="form-status err" role="alert">
          Not sent: {status.message}
        </p>
      )}
    </form>
  );
}
