"""Postgres-backed Store per db/schema.sql (M2->M3).

Optional dependency: ``psycopg`` is imported at module top — this module
is only loaded by ``srv.run_pg`` and driver-gated tests, keeping
``srv.api`` and the core importable with zero third-party packages.

Org rows (tenants/wearers) are provisioning data seeded via
``db/seed_demo.sql``; FK violations surface as psycopg errors which the
API layer maps to JSON 500 (never a dropped connection).
"""
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from ee.calibration import CalibrationRound
from src.audit import AuditEvent
from src.engine import DecodeHypothesis
from src.schemas import (
    CaptureSession,
    ChannelSpec,
    CommandKind,
    CommandLexicon,
    DecodeReport,
    DecoderMetric,
    DecoderProfile,
    Device,
    ElectrodeSite,
    Environment,
    ResultTag,
    SessionStatus,
    SignalRef,
    SignalWindow,
    Utterance,
)
from srv.migrate import MIGRATIONS_DIR, Migration, apply_pending
from srv.store import Store, StoredState


def connect(dsn: str) -> "PostgresStore":
    """Open a PostgresStore against ``dsn``."""
    conn = psycopg.connect(dsn, autocommit=True)
    return PostgresStore(conn)


class PostgresStore(Store):
    """INSERT-per-record write-through; child tables carry ordinals."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def apply_schema(self, sql: str) -> None:
        """Idempotent DDL apply (schema uses IF NOT EXISTS)."""
        with self._conn.cursor() as cur:
            cur.execute(sql)

    def migrate(
        self, migrations_dir: Path = MIGRATIONS_DIR
    ) -> tuple[Migration, ...]:
        """Apply pending db/migrations/ against this connection."""
        return apply_pending(self._conn, migrations_dir)

    def put_device(self, d: Device) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO devices"
                " (id, tenant_id, serial, hardware_rev, firmware_version,"
                "  site_label, enrolled_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (d.id, d.tenant_id, d.serial, d.hardware_rev,
                 d.firmware_version, d.site_label, d.enrolled_at),
            )

    def put_lexicon(self, lx: CommandLexicon) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO command_lexicons"
                " (id, library_key, version, language, decoder_profile,"
                "  commands, result_tag)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (lx.id, lx.library_key, lx.version, lx.language,
                 lx.decoder_profile.value, Jsonb(list(lx.commands)),
                 lx.result_tag.value),
            )

    def put_session(self, s: CaptureSession) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO capture_sessions"
                " (id, tenant_id, device_id, wearer_id, environment,"
                "  status, started_at, ended_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO UPDATE SET"
                "  status = EXCLUDED.status, ended_at = EXCLUDED.ended_at",
                (s.id, s.tenant_id, s.device_id, s.wearer_id,
                 s.environment.value, s.status.value, s.started_at,
                 s.ended_at),
            )
            cur.executemany(
                "INSERT INTO channel_specs"
                " (session_id, ordinal, site, gain, sample_rate_hz)"
                " VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (session_id, ordinal) DO NOTHING",
                [
                    (s.id, i, c.site.value, c.gain, c.sample_rate_hz)
                    for i, c in enumerate(s.channels)
                ],
            )

    def put_signal_refs(
        self, session_id: str, refs: tuple[SignalRef, ...]
    ) -> None:
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO signal_refs"
                " (session_id, ordinal, start_ms, end_ms, signal_hash,"
                "  channel_count)"
                " VALUES (%s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (session_id, ordinal) DO NOTHING",
                [
                    (session_id, i, r.window.start_ms, r.window.end_ms,
                     r.signal_hash, r.channel_count)
                    for i, r in enumerate(refs)
                ],
            )

    def put_utterance(self, u: Utterance) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO utterances"
                " (id, tenant_id, session_id, start_ms, end_ms,"
                "  transcript, confidence, command, created_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (u.id, u.tenant_id, u.session_id, u.window.start_ms,
                 u.window.end_ms, u.transcript, u.confidence,
                 u.command.value if u.command else None, u.created_at),
            )

    def put_report(self, r: DecodeReport) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO decode_reports"
                " (id, tenant_id, session_id, decoder_profile,"
                "  model_version, result_tag, created_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (r.id, r.tenant_id, r.session_id, r.decoder_profile.value,
                 r.model_version, r.result_tag.value, r.created_at),
            )
            cur.executemany(
                "INSERT INTO decoder_metrics"
                " (report_id, ordinal, name, value, evidence)"
                " VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (report_id, name) DO NOTHING",
                [
                    (r.id, i, m.name, m.value, Jsonb(list(m.evidence)))
                    for i, m in enumerate(r.metrics)
                ],
            )

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None:
        with self._conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO audit_events"
                " (seq, at, actor, action, entity_type, entity_id,"
                "  tenant_id, payload, prev_digest, digest)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (seq) DO NOTHING",
                [
                    (e.seq, e.at, e.actor, e.action, e.entity_type,
                     e.entity_id, e.tenant_id, Jsonb(dict(e.payload)),
                     e.prev_digest, e.digest)
                    for e in events
                ],
            )

    def put_calibration_round(
        self,
        *,
        session_id: str,
        wearer_id: str,
        tenant_id: str,
        round: CalibrationRound,
        recorded_at: str,
    ) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO calibration_rounds"
                " (wearer_id, ordinal, session_id, tenant_id,"
                "  hypotheses, expected, recorded_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (wearer_id, ordinal) DO UPDATE SET"
                "  session_id = EXCLUDED.session_id,"
                "  tenant_id = EXCLUDED.tenant_id,"
                "  hypotheses = EXCLUDED.hypotheses,"
                "  expected = EXCLUDED.expected,"
                "  recorded_at = EXCLUDED.recorded_at",
                (
                    wearer_id, round.index, session_id, tenant_id,
                    Jsonb([
                        {
                            "window_start_ms": h.window_start_ms,
                            "window_end_ms": h.window_end_ms,
                            "transcript": h.transcript,
                            "confidence": h.confidence,
                        }
                        for h in round.hypotheses
                    ]),
                    Jsonb([e.value if e else None for e in round.expected]),
                    recorded_at,
                ),
            )

    def list_calibration_rounds(
        self, wearer_id: str
    ) -> tuple[CalibrationRound, ...]:
        with self._conn.cursor() as cur:
            return tuple(
                CalibrationRound(
                    index=r[0],
                    hypotheses=tuple(
                        DecodeHypothesis(
                            window_start_ms=h["window_start_ms"],
                            window_end_ms=h["window_end_ms"],
                            transcript=h["transcript"],
                            confidence=h["confidence"],
                        )
                        for h in r[1]
                    ),
                    expected=tuple(
                        CommandKind(e) if e else None for e in r[2]
                    ),
                )
                for r in cur.execute(
                    "SELECT ordinal, hypotheses, expected"
                    " FROM calibration_rounds WHERE wearer_id = %s"
                    " ORDER BY ordinal",
                    (wearer_id,),
                ).fetchall()
            )

    def load_state(self) -> StoredState:
        with self._conn.cursor() as cur:
            devices = tuple(
                Device(
                    id=r[0], tenant_id=r[1], serial=r[2],
                    hardware_rev=r[3], firmware_version=r[4],
                    site_label=r[5], enrolled_at=r[6],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, serial, hardware_rev,"
                    " firmware_version, site_label, enrolled_at"
                    " FROM devices ORDER BY id"
                ).fetchall()
            )
            lexicons = tuple(
                CommandLexicon(
                    id=r[0], library_key=r[1], version=r[2],
                    language=r[3],
                    decoder_profile=DecoderProfile(r[4]),
                    commands=tuple(r[5]),
                    result_tag=ResultTag(r[6]),
                )
                for r in cur.execute(
                    "SELECT id, library_key, version, language,"
                    " decoder_profile, commands, result_tag"
                    " FROM command_lexicons ORDER BY id"
                ).fetchall()
            )
            channels: dict[str, list[ChannelSpec]] = {}
            for r in cur.execute(
                "SELECT session_id, ordinal, site, gain, sample_rate_hz"
                " FROM channel_specs"
                " ORDER BY session_id, ordinal"
            ).fetchall():
                channels.setdefault(r[0], []).append(
                    ChannelSpec(
                        site=ElectrodeSite(r[2]),
                        gain=r[3], sample_rate_hz=r[4],
                    )
                )
            sessions = tuple(
                CaptureSession(
                    id=r[0], tenant_id=r[1], device_id=r[2],
                    wearer_id=r[3], environment=Environment(r[4]),
                    channels=tuple(channels.get(r[0], ())),
                    status=SessionStatus(r[5]),
                    started_at=r[6], ended_at=r[7],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, device_id, wearer_id,"
                    " environment, status, started_at, ended_at"
                    " FROM capture_sessions ORDER BY id"
                ).fetchall()
            )
            signal_refs = tuple(
                (r[0], SignalRef(
                    window=SignalWindow(r[2], r[3]),
                    signal_hash=r[4], channel_count=r[5],
                ))
                for r in cur.execute(
                    "SELECT session_id, ordinal, start_ms, end_ms,"
                    " signal_hash, channel_count"
                    " FROM signal_refs"
                    " ORDER BY session_id, ordinal"
                ).fetchall()
            )
            utterances = tuple(
                Utterance(
                    id=r[0], tenant_id=r[1], session_id=r[2],
                    window=SignalWindow(r[3], r[4]),
                    transcript=r[5], confidence=r[6],
                    command=CommandKind(r[7]) if r[7] else None,
                    created_at=r[8],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, session_id, start_ms, end_ms,"
                    " transcript, confidence, command, created_at"
                    " FROM utterances ORDER BY id"
                ).fetchall()
            )
            metrics: dict[str, list[DecoderMetric]] = {}
            for r in cur.execute(
                "SELECT report_id, ordinal, name, value, evidence"
                " FROM decoder_metrics ORDER BY report_id, ordinal"
            ).fetchall():
                metrics.setdefault(r[0], []).append(
                    DecoderMetric(
                        name=r[2], value=r[3],
                        evidence=tuple(r[4]),
                    )
                )
            reports = tuple(
                DecodeReport(
                    id=r[0], tenant_id=r[1], session_id=r[2],
                    decoder_profile=DecoderProfile(r[3]),
                    model_version=r[4],
                    metrics=tuple(metrics.get(r[0], ())),
                    result_tag=ResultTag(r[5]), created_at=r[6],
                )
                for r in cur.execute(
                    "SELECT id, tenant_id, session_id, decoder_profile,"
                    " model_version, result_tag, created_at"
                    " FROM decode_reports ORDER BY id"
                ).fetchall()
            )
            audit_events = tuple(
                AuditEvent(
                    seq=r[0], at=r[1], actor=r[2], action=r[3],
                    entity_type=r[4], entity_id=r[5], tenant_id=r[6],
                    payload=tuple(sorted(r[7].items())),
                    prev_digest=r[8], digest=r[9],
                )
                for r in cur.execute(
                    "SELECT seq, at, actor, action, entity_type,"
                    " entity_id, tenant_id, payload, prev_digest, digest"
                    " FROM audit_events ORDER BY seq"
                ).fetchall()
            )
        return StoredState(
            devices=devices,
            lexicons=lexicons,
            sessions=sessions,
            signal_refs=signal_refs,
            utterances=utterances,
            reports=reports,
            audit_events=audit_events,
        )
