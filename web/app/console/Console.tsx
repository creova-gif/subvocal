"use client";

import { useEffect, useMemo, useState } from "react";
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
  DecodeHypothesisBody,
  DecodeReport,
  DecodeRequest,
  Device,
  Environment,
  ResultTag,
  SignalRef,
  Tenant,
  Wearer,
} from "@/lib/schema";

const ENVIRONMENTS: Environment[] = [
  "factory",
  "clinic",
  "field_ops",
  "consumer",
];

const RESULT_TAGS: ResultTag[] = [
  "synthetic",
  "laboratory",
  "pilot",
  "production",
];

const SHARE_KEY = "sv.shares";

type LogLevel = "ok" | "warn" | "err";
type LogEntry = { at: string; tag: string; text: string; level: LogLevel };
type Fixture = {
  model_version: string;
  hypotheses: DecodeRequest["hypotheses"];
};
type LoadState = "loading" | "ready" | "error";
type CloseMode = "synthetic" | "pasted";

const STARTER_HYPOTHESIS: DecodeHypothesisBody = {
  window_start_ms: 0,
  window_end_ms: 640,
  transcript: "status report",
  confidence: 0.9,
};

function parseSignalRefs(raw: string): SignalRef[] {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error("signal refs must be a JSON array");
  }
  if (!Array.isArray(parsed) || parsed.length === 0) {
    throw new Error("signal refs must be a non-empty JSON array");
  }
  return parsed.map((item, i) => {
    const ref = item as Partial<SignalRef>;
    const hash = String(ref.signal_hash ?? "");
    const start = Number(ref.window?.start_ms);
    const end = Number(ref.window?.end_ms);
    if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
      throw new Error(`ref ${i + 1}: window needs start_ms < end_ms`);
    }
    if (!/^[0-9a-f]{64}$/i.test(hash)) {
      throw new Error(`ref ${i + 1}: signal_hash must be 64 hex chars`);
    }
    return {
      window: { start_ms: start, end_ms: end },
      signal_hash: hash.toLowerCase(),
      channel_count: Number(ref.channel_count) || DEFAULT_CHANNELS.length,
    };
  });
}

export default function Console() {
  const [sessions, setSessions] = useState<CaptureSession[]>([]);
  const [lexicons, setLexicons] = useState<CommandLexicon[]>([]);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [wearers, setWearers] = useState<Wearer[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [auditHead, setAuditHead] = useState<string | null>(null);
  const [reports, setReports] = useState<Record<string, DecodeReport>>({});
  const [shares, setShares] = useState<Record<string, string>>({});
  const [fixture, setFixture] = useState<Fixture | null>(null);
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [failed, setFailed] = useState<string[]>([]);
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  const [tenantId, setTenantId] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const [wearerId, setWearerId] = useState("");
  const [env, setEnv] = useState<Environment>("field_ops");
  const [lexiconId, setLexiconId] = useState("");

  const [hypos, setHypos] = useState<DecodeHypothesisBody[]>([
    STARTER_HYPOTHESIS,
  ]);
  const [modelVersion, setModelVersion] = useState("console-staged");
  const [resultTag, setResultTag] = useState<ResultTag>("synthetic");

  const [closeMode, setCloseMode] = useState<CloseMode>("synthetic");
  const [closeCount, setCloseCount] = useState(3);
  const [closeWindowMs, setCloseWindowMs] = useState(640);
  const [manualRefs, setManualRefs] = useState("");

  const active = sessions.find((s) => s.status === "capturing");
  const device = devices.find((d) => d.id === deviceId);
  const lexicon = lexicons.find((l) => l.id === lexiconId);

  const tenantWearers = useMemo(
    () => wearers.filter((w) => w.tenant_id === tenantId),
    [wearers, tenantId],
  );
  const tenantDevices = useMemo(
    () => devices.filter((d) => d.tenant_id === tenantId),
    [devices, tenantId],
  );

  function note(tag: string, text: string, level: LogLevel = "ok") {
    const at = new Date().toISOString().slice(11, 19);
    setLog((l) => [{ at, tag, text, level }, ...l].slice(0, 40));
  }

  async function refresh() {
    const sources: [string, string][] = [
      ["sessions", "/api/sessions"],
      ["lexicons", "/api/lexicons"],
      ["health", "/api/health"],
      ["tenants", "/api/tenants"],
      ["wearers", "/api/wearers"],
      ["devices", "/api/devices"],
      ["reports", "/api/reports"],
    ];
    const settled = await Promise.allSettled(
      sources.map(([, url]) =>
        fetch(url, { cache: "no-store" }).then((r) =>
          r.ok ? r.json() : Promise.reject(new Error(`${r.status}`)),
        ),
      ),
    );
    const bad = settled
      .map((r, i) => (r.status === "rejected" ? sources[i][0] : null))
      .filter((x): x is string => x !== null);
    const get = (i: number) =>
      settled[i].status === "fulfilled"
        ? (settled[i] as PromiseFulfilledResult<Record<string, unknown>>).value
        : {};

    const [s, lx, h, tn, wr, dv, rp] = [0, 1, 2, 3, 4, 5, 6].map(get);
    setSessions((s.sessions as CaptureSession[]) ?? []);
    setLexicons((lx.lexicons as CommandLexicon[]) ?? []);
    setAuditHead((h.audit_head as string) ?? null);
    setTenants((tn.tenants as Tenant[]) ?? []);
    setWearers((wr.wearers as Wearer[]) ?? []);
    setDevices((dv.devices as Device[]) ?? []);
    setReports(
      Object.fromEntries(
        ((rp.reports ?? []) as DecodeReport[]).map((r) => [r.session_id, r]),
      ),
    );

    try {
      const res = await fetch("/decode.fixture.json", { cache: "no-store" });
      if (res.ok) {
        const fx = (await res.json()) as Fixture;
        setFixture(fx);
        setModelVersion(fx.model_version);
        setHypos((rows) =>
          rows.length === 1 && rows[0].transcript === STARTER_HYPOTHESIS.transcript
            ? fx.hypotheses
            : rows,
        );
      }
    } catch {
      /* fixture is an optional prefill, not a dependency */
    }

    setFailed(bad);
    setLoadState(bad.length === sources.length ? "error" : "ready");
    return bad;
  }

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(SHARE_KEY);
      if (raw) setShares(JSON.parse(raw) as Record<string, string>);
    } catch {
      /* storage unavailable — shares just won't persist */
    }
    void refresh()
      .then((bad) => {
        if (bad.length > 0)
          note("upstream", `unreachable: ${bad.join(", ")}`, "err");
      })
      .catch((e) => {
        setLoadState("error");
        note("upstream", String(e), "err");
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* Reconcile selections whenever org data shifts — no fabricated ids. */
  useEffect(() => {
    if (tenants.length > 0 && !tenants.some((t) => t.id === tenantId)) {
      setTenantId(tenants[0].id);
    }
  }, [tenants, tenantId]);
  useEffect(() => {
    if (!tenantWearers.some((w) => w.id === wearerId)) {
      setWearerId(tenantWearers[0]?.id ?? "");
    }
  }, [tenantWearers, wearerId]);
  useEffect(() => {
    if (!tenantDevices.some((d) => d.id === deviceId)) {
      setDeviceId(tenantDevices[0]?.id ?? "");
    }
  }, [tenantDevices, deviceId]);
  useEffect(() => {
    if (lexicons.length > 0 && !lexicons.some((l) => l.id === lexiconId)) {
      setLexiconId(lexicons[0].id);
    }
  }, [lexicons, lexiconId]);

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
        note("open", `rejected: ${payload.error}`, "err");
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
      let signalRefs: SignalRef[];
      if (closeMode === "synthetic") {
        const acc = new SignalRefAccumulator(s.channels.length);
        const stride = closeWindowMs + 160;
        for (let i = 0; i < closeCount; i++) {
          const start = i * stride;
          await acc.addWindow(start, start + closeWindowMs, demoFrames(start));
        }
        signalRefs = acc.build(new Date().toISOString()).signal_refs;
      } else {
        try {
          signalRefs = parseSignalRefs(manualRefs);
        } catch (e) {
          note("close", (e as Error).message, "err");
          return;
        }
      }
      const res = await fetch(`/api/sessions/${s.id}/close`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          signal_refs: signalRefs,
          ended_at: new Date().toISOString(),
        }),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("close", `rejected: ${payload.error}`, "err");
        return;
      }
      note(
        "windows accepted",
        `${signalRefs.length} refs · ${s.channels.length}ch${
          closeMode === "synthetic" ? " · synthetic" : ""
        }`,
      );
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function decodeSession(s: CaptureSession) {
    setBusy(true);
    try {
      if (!lexicon) {
        note("decode", "no lexicon registered on this deployment", "warn");
        return;
      }
      const staged = hypos.filter((h) => h.transcript.trim().length > 0);
      if (staged.length === 0) {
        note("decode", "stage at least one hypothesis first", "warn");
        return;
      }
      for (const h of staged) {
        if (!(h.confidence >= 0 && h.confidence <= 1)) {
          note("decode", "confidence must be between 0 and 1", "err");
          return;
        }
        if (!(h.window_end_ms > h.window_start_ms)) {
          note("decode", "hypothesis window needs end > start", "err");
          return;
        }
      }
      const req = buildDecodeRequest(
        lexicon.decoder_profile,
        modelVersion.trim() || "console-staged",
        lexicon.id,
        staged,
        new Date().toISOString(),
        resultTag,
      );
      const res = await fetch(`/api/sessions/${s.id}/decode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      });
      const payload = await res.json();
      if (!res.ok) {
        note("decode", `rejected: ${payload.error}`, "err");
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
        note("share", `rejected: ${payload.error}`, "err");
        return;
      }
      const token = String(payload.path).split("/").pop() ?? "";
      setShares((prev) => {
        const next = { ...prev, [report.id]: token };
        try {
          sessionStorage.setItem(SHARE_KEY, JSON.stringify(next));
        } catch {
          /* non-fatal */
        }
        return next;
      });
      note("proof minted", `share link live for ${report.id}`);
    } finally {
      setBusy(false);
    }
  }

  function setHypo(i: number, patch: Partial<DecodeHypothesisBody>) {
    setHypos((rows) =>
      rows.map((r, j) => (j === i ? { ...r, ...patch } : r)),
    );
  }

  const canOpen =
    !busy && !active && tenantId !== "" && wearerId !== "" && deviceId !== "";
  const stagedCount = hypos.filter((h) => h.transcript.trim() !== "").length;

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
            </>
          ) : (
            <span className="idle">idle — no open session</span>
          )}
        </span>
      </header>

      {/* ── Left rail: org context + session-open ── */}
      <aside className="rail">
        <h3 className="rail-h">organization</h3>
        {loadState === "ready" && tenants.length === 0 ? (
          <p className="empty-org">
            no tenant provisioned on this deployment.
            <br />
            <span className="empty-org-how">
              run scripts/partner_kit.sh or POST /v1/tenants
            </span>
          </p>
        ) : (
          <dl className="kv">
            <div className="row">
              <dt>tenant</dt>
              <dd>
                <select
                  value={tenantId}
                  onChange={(e) => setTenantId(e.target.value)}
                  aria-label="tenant"
                >
                  {tenants.length === 0 && <option value="">—</option>}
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
                  {tenantWearers.length === 0 && (
                    <option value="">none enrolled</option>
                  )}
                  {tenantWearers.map((w) => (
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
          </dl>
        )}

        <h3 className="rail-h">device</h3>
        <div className="dev-id">
          <select
            className="dev-select"
            value={deviceId}
            onChange={(e) => setDeviceId(e.target.value)}
            aria-label="device"
          >
            {tenantDevices.length === 0 && (
              <option value="">no patch enrolled</option>
            )}
            {tenantDevices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.id}
              </option>
            ))}
          </select>
        </div>
        {device && (
          <dl className="kv">
            <div className="row">
              <dt>serial</dt>
              <dd>{device.serial}</dd>
            </div>
            <div className="row">
              <dt>hardware</dt>
              <dd>
                {device.hardware_rev} · fw {device.firmware_version}
              </dd>
            </div>
            {device.site_label && (
              <div className="row">
                <dt>site</dt>
                <dd>{device.site_label}</dd>
              </div>
            )}
          </dl>
        )}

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
            disabled={!canOpen}
            onClick={openSession}
          >
            {active ? "session capturing" : "open session"}
          </button>
          {loadState === "ready" &&
            tenants.length > 0 &&
            (wearerId === "" || deviceId === "") && (
              <p className="open-hint">
                {wearerId === "" && deviceId === ""
                  ? "enroll a wearer and a patch first"
                  : wearerId === ""
                    ? "enroll a wearer for this tenant first"
                    : "enroll a patch for this tenant first"}
              </p>
            )}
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

        {loadState === "loading" && (
          <p className="feed-empty">connecting to upstream…</p>
        )}
        {loadState === "error" && (
          <div className="feed-error" role="alert">
            <span>
              upstream unreachable — is the API on{" "}
              {process.env.NEXT_PUBLIC_API_HINT ?? "localhost:8321"}?
            </span>
            <button className="ghost" onClick={() => void refresh()}>
              retry
            </button>
          </div>
        )}
        {loadState === "ready" && failed.length > 0 && (
          <div className="feed-error" role="alert">
            <span>upstream: {failed.join(", ")} unreachable</span>
            <button className="ghost" onClick={() => void refresh()}>
              retry
            </button>
          </div>
        )}
        {loadState === "ready" && sessions.length === 0 && (
          <p className="feed-empty">
            no sessions on this deployment — open one from the left rail
          </p>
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
                {s.status === "closed" && (
                  <button
                    disabled={busy || stagedCount === 0 || !lexicon}
                    title={
                      !lexicon
                        ? "no lexicon registered"
                        : stagedCount === 0
                          ? "stage a hypothesis in the right rail first"
                          : undefined
                    }
                    onClick={() => decodeSession(s)}
                  >
                    decode ({stagedCount} staged)
                  </button>
                )}
                {report && (
                  <button disabled={busy} onClick={() => shareReport(report)}>
                    share report
                  </button>
                )}
                {report && shares[report.id] && (
                  <a className="proof-link" href={`/proof/${shares[report.id]}`}>
                    proof link →
                  </a>
                )}
                {report && (
                  <span className="sess-report-meta">
                    {report.metrics.length} metrics · {report.result_tag} ·{" "}
                    {report.model_version}
                  </span>
                )}
              </div>

              {s.status === "capturing" && (
                <div className="close-panel">
                  <div className="seg" role="tablist" aria-label="close mode">
                    <button
                      role="tab"
                      aria-selected={closeMode === "synthetic"}
                      className={closeMode === "synthetic" ? "on" : ""}
                      onClick={() => setCloseMode("synthetic")}
                    >
                      synthetic windows
                    </button>
                    <button
                      role="tab"
                      aria-selected={closeMode === "pasted"}
                      className={closeMode === "pasted" ? "on" : ""}
                      onClick={() => setCloseMode("pasted")}
                    >
                      pasted signal refs
                    </button>
                  </div>
                  {closeMode === "synthetic" ? (
                    <div className="close-fields">
                      <label>
                        windows
                        <input
                          type="number"
                          min={1}
                          max={50}
                          value={closeCount}
                          onChange={(e) =>
                            setCloseCount(
                              Math.max(
                                1,
                                Math.min(50, Number(e.target.value) || 1),
                              ),
                            )
                          }
                        />
                      </label>
                      <label>
                        window ms
                        <input
                          type="number"
                          min={100}
                          max={5000}
                          step={10}
                          value={closeWindowMs}
                          onChange={(e) =>
                            setCloseWindowMs(
                              Math.max(
                                100,
                                Math.min(5000, Number(e.target.value) || 640),
                              ),
                            )
                          }
                        />
                      </label>
                      <button
                        disabled={busy}
                        onClick={() => closeSession(s)}
                      >
                        close — {closeCount} synthetic windows
                      </button>
                    </div>
                  ) : (
                    <div className="close-fields stack">
                      <textarea
                        value={manualRefs}
                        onChange={(e) => setManualRefs(e.target.value)}
                        spellCheck={false}
                        placeholder={
                          '[{"window":{"start_ms":0,"end_ms":640},"signal_hash":"<64 hex>","channel_count":4}]'
                        }
                        aria-label="signal refs JSON"
                      />
                      <button
                        disabled={busy || manualRefs.trim() === ""}
                        onClick={() => closeSession(s)}
                      >
                        close — pasted refs
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </section>

      {/* ── Right rail: staged decode + event log ── */}
      <aside className="rail right">
        <h3 className="rail-h">staged decode</h3>
        <div className="staged-editor">
          <dl className="kv">
            <div className="row">
              <dt>lexicon</dt>
              <dd>
                <select
                  value={lexiconId}
                  onChange={(e) => setLexiconId(e.target.value)}
                  aria-label="lexicon"
                >
                  {lexicons.length === 0 && (
                    <option value="">none registered</option>
                  )}
                  {lexicons.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.library_key} v{l.version}
                    </option>
                  ))}
                </select>
              </dd>
            </div>
            <div className="row">
              <dt>model</dt>
              <dd>
                <input
                  className="hy-inline"
                  value={modelVersion}
                  onChange={(e) => setModelVersion(e.target.value)}
                  aria-label="model version"
                />
              </dd>
            </div>
            <div className="row">
              <dt>evidence</dt>
              <dd>
                <select
                  value={resultTag}
                  onChange={(e) => setResultTag(e.target.value as ResultTag)}
                  aria-label="result tag"
                >
                  {RESULT_TAGS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </dd>
            </div>
          </dl>

          <table className="hy-table">
            <thead>
              <tr>
                <th>start</th>
                <th>end</th>
                <th>transcript</th>
                <th>conf</th>
                <th aria-label="remove" />
              </tr>
            </thead>
            <tbody>
              {hypos.map((h, i) => (
                <tr key={i}>
                  <td>
                    <input
                      type="number"
                      min={0}
                      value={h.window_start_ms}
                      onChange={(e) =>
                        setHypo(i, {
                          window_start_ms: Number(e.target.value) || 0,
                        })
                      }
                      aria-label={`hypothesis ${i + 1} window start`}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      value={h.window_end_ms}
                      onChange={(e) =>
                        setHypo(i, {
                          window_end_ms: Number(e.target.value) || 0,
                        })
                      }
                      aria-label={`hypothesis ${i + 1} window end`}
                    />
                  </td>
                  <td>
                    <input
                      value={h.transcript}
                      onChange={(e) =>
                        setHypo(i, { transcript: e.target.value })
                      }
                      aria-label={`hypothesis ${i + 1} transcript`}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      max={1}
                      step={0.01}
                      value={h.confidence}
                      onChange={(e) =>
                        setHypo(i, { confidence: Number(e.target.value) })
                      }
                      aria-label={`hypothesis ${i + 1} confidence`}
                    />
                  </td>
                  <td>
                    <button
                      className="hy-del"
                      aria-label={`remove hypothesis ${i + 1}`}
                      onClick={() =>
                        setHypos((rows) => rows.filter((_, j) => j !== i))
                      }
                    >
                      ×
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="hy-btns">
            <button
              className="ghost"
              onClick={() =>
                setHypos((rows) => [
                  ...rows,
                  {
                    window_start_ms:
                      (rows[rows.length - 1]?.window_end_ms ?? 0) + 160,
                    window_end_ms:
                      (rows[rows.length - 1]?.window_end_ms ?? 0) + 800,
                    transcript: "",
                    confidence: 0.5,
                  },
                ])
              }
            >
              + hypothesis
            </button>
            {fixture && (
              <button
                className="ghost"
                onClick={() => {
                  setHypos(fixture.hypotheses);
                  setModelVersion(fixture.model_version);
                }}
              >
                load fixture
              </button>
            )}
          </div>
          <p className="staged-meta">
            {stagedCount} hypothes{stagedCount === 1 ? "is" : "es"} staged —
            caller-supplied; the engine classifies and notarizes, it does not
            invent
          </p>
        </div>

        <h3 className="rail-h">event log</h3>
        <ul className="evlog" aria-live="polite">
          {log.length === 0 && <li className="ev-sub">awaiting input…</li>}
          {log.map((e, i) => (
            <li key={i} data-level={e.level}>
              <span className="ev-at">{e.at}</span>
              <span className="ev-tag">{e.tag}</span>
              <span className="ev-sub">{e.text}</span>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}
