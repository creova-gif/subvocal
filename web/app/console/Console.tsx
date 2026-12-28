"use client";

import { useEffect, useState } from "react";
import {
  DEFAULT_CHANNELS,
  SignalRefAccumulator,
  buildDecodeRequest,
  buildOpenSession,
  demoFrames,
} from "@/lib/capture";
import type {
  CaptureSession,
  CommandLexicon,
  DecodeReport,
  DecodeRequest,
  Environment,
  Tenant,
  Wearer,
} from "@/lib/schema";

const ENVIRONMENTS: Environment[] = [
  "factory",
  "clinic",
  "field_ops",
  "consumer",
];

type LogEntry = { tag: string; text: string };

export default function Console() {
  const [sessions, setSessions] = useState<CaptureSession[]>([]);
  const [lexicons, setLexicons] = useState<CommandLexicon[]>([]);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [wearers, setWearers] = useState<Wearer[]>([]);
  const [auditHead, setAuditHead] = useState<string | null>(null);
  const [reports, setReports] = useState<Record<string, DecodeReport>>({});
  const [shares, setShares] = useState<Record<string, string>>({});
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  const [tenantId, setTenantId] = useState("demo-tenant");
  const [deviceId, setDeviceId] = useState("demo-patch-01");
  const [wearerId, setWearerId] = useState("demo-wearer");
  const [env, setEnv] = useState<Environment>("field_ops");

  function note(tag: string, text: string) {
    setLog((l) => [{ tag, text }, ...l].slice(0, 40));
  }

  async function refresh() {
    const [s, lx, h, tn, wr, rp] = await Promise.all([
      fetch("/api/sessions", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/lexicons", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/health", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/tenants", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/wearers", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/reports", { cache: "no-store" }).then((r) => r.json()),
    ]);
    setSessions(s.sessions ?? []);
    setLexicons(lx.lexicons ?? []);
    setAuditHead(h.audit_head ?? null);
    setTenants(tn.tenants ?? []);
    setWearers(wr.wearers ?? []);
    setReports(
      Object.fromEntries(
        ((rp.reports ?? []) as DecodeReport[]).map((r) => [r.session_id, r]),
      ),
    );
  }

  useEffect(() => {
    void refresh().catch((e) => note("error", String(e)));
  }, []);

  async function openSession() {
    setBusy(true);
    try {
      const req = buildOpenSession(
        tenantId,
        deviceId,
        wearerId,
        env,
        new Date().toISOString(),
      );
      const res = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("open", `rejected: ${payload.error}`);
        return;
      }
      note("open", `session ${payload.id} capturing (${env})`);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function closeSession(s: CaptureSession) {
    setBusy(true);
    try {
      const acc = new SignalRefAccumulator(s.channels.length);
      for (let i = 0; i < 3; i++) {
        const start = i * 800;
        await acc.addWindow(start, start + 640, demoFrames(start));
      }
      const res = await fetch(`/api/sessions/${s.id}/close`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(acc.build(new Date().toISOString())),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("close", `rejected: ${payload.error}`);
        return;
      }
      note("close", `session ${s.id} closed — 3 windows hashed`);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function decodeSession(s: CaptureSession) {
    setBusy(true);
    try {
      const lexicon = lexicons[0];
      if (!lexicon) {
        note("decode", "no lexicon registered on this deployment");
        return;
      }
      const fixture = (await fetch("/decode.fixture.json").then((r) =>
        r.json(),
      )) as { model_version: string; hypotheses: DecodeRequest["hypotheses"] };
      const req = buildDecodeRequest(
        lexicon.decoder_profile,
        fixture.model_version,
        lexicon.id,
        fixture.hypotheses,
        new Date().toISOString(),
      );
      const res = await fetch(`/api/sessions/${s.id}/decode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("decode", `rejected: ${payload.error}`);
        return;
      }
      const report = payload as DecodeReport;
      setReports((r) => ({ ...r, [s.id]: report }));
      note(
        "decode",
        `report ${report.id} — ${report.metrics.length} metrics, ` +
          `${report.result_tag} data`,
      );
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function shareReport(report: DecodeReport) {
    setBusy(true);
    try {
      const res = await fetch("/api/share", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ report_id: report.id }),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("share", `rejected: ${payload.error}`);
        return;
      }
      const token = String(payload.path).split("/").pop() ?? "";
      setShares((s) => ({ ...s, [report.id]: token }));
      note("share", `proof link minted for ${report.id}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="panel">
        <h2>New capture session</h2>
        <div className="toolbar">
          <label>
            tenant
            <select
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
            >
              {tenants.length === 0 && <option value={tenantId}>{tenantId}</option>}
              {tenants.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.slug}
                </option>
              ))}
            </select>
          </label>
          <label>
            device
            <input
              value={deviceId}
              onChange={(e) => setDeviceId(e.target.value)}
            />
          </label>
          <label>
            wearer
            <select
              value={wearerId}
              onChange={(e) => setWearerId(e.target.value)}
            >
              {wearers.filter((w) => w.tenant_id === tenantId)
                .length === 0 && (
                <option value={wearerId}>{wearerId}</option>
              )}
              {wearers
                .filter((w) => w.tenant_id === tenantId)
                .map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.display_name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            environment
            <select
              value={env}
              onChange={(e) => setEnv(e.target.value as Environment)}
            >
              {ENVIRONMENTS.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <button className="primary" disabled={busy} onClick={openSession}>
            open session
          </button>
        </div>
        <p className="hint">
          channel layout:{" "}
          {DEFAULT_CHANNELS.map(
            (c) => `${c.site}@${c.sample_rate_hz}Hz×${c.gain}`,
          ).join(", ")}
        </p>
      </div>

      <div className="panel">
        <h2>Sessions</h2>
        <table>
          <thead>
            <tr>
              <th>session</th>
              <th>env</th>
              <th>status</th>
              <th>channels</th>
              <th>started</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {sessions.map((s) => {
              const report = reports[s.id];
              return (
                <tr key={s.id}>
                  <td>{s.id}</td>
                  <td>{s.environment}</td>
                  <td>
                    <span className={`status ${s.status}`}>{s.status}</span>
                  </td>
                  <td>{s.channels.length}</td>
                  <td>{s.started_at.slice(0, 19)}</td>
                  <td>
                    {s.status === "capturing" && (
                      <button disabled={busy} onClick={() => closeSession(s)}>
                        close (3 windows)
                      </button>
                    )}
                    {s.status === "closed" && (
                      <button disabled={busy} onClick={() => decodeSession(s)}>
                        decode
                      </button>
                    )}
                    {report && (
                      <button
                        disabled={busy}
                        onClick={() => shareReport(report)}
                      >
                        share report
                      </button>
                    )}
                    {report && shares[report.id] && (
                      <div className="hint">
                        <a href={`/proof/${shares[report.id]}`}>proof link →</a>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
            {sessions.length === 0 && (
              <tr>
                <td colSpan={6} className="hint">
                  no sessions on this deployment
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <p className="hint">
          audit head {auditHead ? `${auditHead.slice(0, 24)}…` : "—"} ·{" "}
          {lexicons.length} lexicon(s) registered
        </p>
      </div>

      <div className="log">
        <h2>Event log</h2>
        {log.map((e, i) => (
          <div className="ev" key={i}>
            <span className="tag">{e.tag}</span>
            {e.text}
          </div>
        ))}
      </div>
    </>
  );
}
