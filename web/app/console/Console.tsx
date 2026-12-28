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

type LogEntry = { at: string; tag: string; text: string };
type Fixture = {
  model_version: string;
  hypotheses: DecodeRequest["hypotheses"];
};

export default function Console() {
  const [sessions, setSessions] = useState<CaptureSession[]>([]);
  const [lexicons, setLexicons] = useState<CommandLexicon[]>([]);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [wearers, setWearers] = useState<Wearer[]>([]);
  const [auditHead, setAuditHead] = useState<string | null>(null);
  const [reports, setReports] = useState<Record<string, DecodeReport>>({});
  const [shares, setShares] = useState<Record<string, string>>({});
  const [fixture, setFixture] = useState<Fixture | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  const [tenantId, setTenantId] = useState("demo-tenant");
  const [deviceId, setDeviceId] = useState("demo-patch-01");
  const [wearerId, setWearerId] = useState("demo-wearer");
  const [env, setEnv] = useState<Environment>("field_ops");

  const active = sessions.find((s) => s.status === "capturing");

  function note(tag: string, text: string) {
    const at = new Date().toISOString().slice(11, 19);
    setLog((l) => [{ at, tag, text }, ...l].slice(0, 40));
  }

  async function refresh() {
    const [s, lx, h, tn, wr, rp, fx] = await Promise.all([
      fetch("/api/sessions", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/lexicons", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/health", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/tenants", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/wearers", { cache: "no-store" }).then((r) => r.json()),
      fetch("/api/reports", { cache: "no-store" }).then((r) => r.json()),
      fetch("/decode.fixture.json", { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null),
    ]);
    setSessions(s.sessions ?? []);
    setLexicons(lx.lexicons ?? []);
    setAuditHead(h.audit_head ?? null);
    setTenants(tn.tenants ?? []);
    setWearers(wr.wearers ?? []);
    setFixture(fx as Fixture);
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
      note("session opened", `${payload.id} · ${env}`);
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
      note("window accepted", `${s.channels.length}ch · 3 windows hashed`);
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function decodeSession(s: CaptureSession) {
    setBusy(true);
    try {
      const lexicon = lexicons[0];
      if (!lexicon || !fixture) {
        note("decode", "no lexicon registered on this deployment");
        return;
      }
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
        "hypothesis committed",
        `report ${report.id} — ${report.metrics.length} metrics`,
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
      note("proof minted", `share link live for ${report.id}`);
    } finally {
      setBusy(false);
    }
  }

  const lexicon = lexicons[0];
  const staged = fixture?.hypotheses[0];

  return (
    <div className="instrument-grid">
      {/* ── Top bar ── */}
      <header className="inst-bar">
        <span className="inst-id">
          <span className="burst" aria-hidden="true">
            <i style={{ height: 5 }} />
            <i style={{ height: 9 }} />
            <i style={{ height: 14 }} />
            <i style={{ height: 10 }} />
            <i style={{ height: 5 }} />
          </span>
          subvocal
          <span className="crumb">/ {active ? active.id : "field console"}</span>
        </span>
        <span className="inst-state">
          {active ? (
            <>
              <span className="rec">● capturing</span>
              <span className="elapsed">
                {active.started_at.slice(11, 19)}Z
              </span>
              <button
                className="ghost"
                disabled={busy}
                onClick={() => closeSession(active)}
              >
                Close session
              </button>
            </>
          ) : (
            <span className="idle">idle — no open session</span>
          )}
        </span>
      </header>

      {/* ── Left rail: device + session-open ── */}
      <aside className="rail">
        <h3 className="rail-h">device</h3>
        <div className="dev-id">
          <input
            value={deviceId}
            onChange={(e) => setDeviceId(e.target.value)}
            aria-label="device id"
          />
        </div>
        <dl className="kv">
          <div className="row">
            <dt>tenant</dt>
            <dd>
              <select
                value={tenantId}
                onChange={(e) => setTenantId(e.target.value)}
                aria-label="tenant"
              >
                {tenants.length === 0 && (
                  <option value={tenantId}>{tenantId}</option>
                )}
                {tenants.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.slug}
                  </option>
                ))}
              </select>
            </dd>
          </div>
          <div className="row">
            <dt>wearer</dt>
            <dd>
              <select
                value={wearerId}
                onChange={(e) => setWearerId(e.target.value)}
                aria-label="wearer"
              >
                {wearers.filter((w) => w.tenant_id === tenantId).length ===
                  0 && <option value={wearerId}>{wearerId}</option>}
                {wearers
                  .filter((w) => w.tenant_id === tenantId)
                  .map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.display_name}
                    </option>
                  ))}
              </select>
            </dd>
          </div>
          <div className="row">
            <dt>environment</dt>
            <dd>
              <select
                value={env}
                onChange={(e) => setEnv(e.target.value as Environment)}
                aria-label="environment"
              >
                {ENVIRONMENTS.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </dd>
          </div>
          <div className="row">
            <dt>lexicon</dt>
            <dd>{lexicon ? `${lexicon.library_key} v${lexicon.version}` : "—"}</dd>
          </div>
        </dl>

        <h3 className="rail-h">channel layout</h3>
        <ul className="chan-health">
          {DEFAULT_CHANNELS.map((c, i) => (
            <li key={c.site}>
              <span className="dot ok" aria-hidden="true" />
              <span className="ch">CH-{String(i + 1).padStart(2, "0")}</span>
              <span className="ch-site">{c.site}</span>
              <span className="spec">
                {c.sample_rate_hz / 1000}kHz ×{c.gain}
              </span>
            </li>
          ))}
        </ul>

        <div className="rail-foot">
          <div className="audit-line">
            <span>audit head</span>
            <span className="digest">
              {auditHead ? `${auditHead.slice(0, 12)}…` : "—"}
            </span>
          </div>
          <button
            className="primary block"
            disabled={busy}
            onClick={openSession}
          >
            open session
          </button>
        </div>
      </aside>

      {/* ── Center: session feed ── */}
      <section className="feed">
        <header className="feed-h">
          <span>session feed — capture · close · decode</span>
          <span className="feed-meta">
            {lexicons.length} lexicon{lexicons.length === 1 ? "" : "s"}{" "}
            registered
          </span>
        </header>
        {sessions.length === 0 && (
          <p className="feed-empty">no sessions on this deployment</p>
        )}
        {sessions.map((s) => {
          const report = reports[s.id];
          return (
            <div className="sess-row" key={s.id}>
              <div className="sess-top">
                <span className="sess-id">{s.id}</span>
                <span className={`status ${s.status}`}>{s.status}</span>
                <span className="sess-env">{s.environment}</span>
                <span className="sess-meta">
                  {s.channels.length}ch · {s.started_at.slice(0, 19)}Z
                </span>
              </div>
              <div className="sess-actions">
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
                  <a className="proof-link" href={`/proof/${shares[report.id]}`}>
                    proof link →
                  </a>
                )}
              </div>
            </div>
          );
        })}
      </section>

      {/* ── Right rail: event log + staged decode ── */}
      <aside className="rail right">
        <h3 className="rail-h">event log</h3>
        <ul className="evlog" aria-live="polite">
          {log.length === 0 && <li className="ev-sub">awaiting input…</li>}
          {log.map((e, i) => (
            <li key={i}>
              <span className="ev-at">{e.at}</span>
              <span className="ev-tag">{e.tag}</span>
              <span className="ev-sub">{e.text}</span>
            </li>
          ))}
        </ul>
        <div className="staged">
          <h4>staged hypotheses</h4>
          {staged ? (
            <>
              <p className="staged-q">“{staged.transcript}”</p>
              <p className="staged-meta">
                {fixture?.hypotheses.length} windows · conf{" "}
                {staged.confidence.toFixed(2)} · model{" "}
                {fixture?.model_version}
              </p>
            </>
          ) : (
            <p className="staged-meta">decode fixture not loaded</p>
          )}
        </div>
      </aside>
    </div>
  );
}
