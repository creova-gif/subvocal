"""Postgres-backed Store per db/schema.sql (M2->M3).

Optional dependency: ``psycopg`` is imported at module top — this module
is only loaded by ``srv.run_pg`` and driver-gated tests, keeping
``srv.api`` and the core importable with zero third-party packages.

Org rows (tenants/wearers) round-trip through this store so the API can
enforce existence at session open on every backend (ADR-013); seed
provisioning via ``db/seed_demo.sql`` still works unchanged.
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
    InquiryKind,
    PartnerInquiry,
    ResultTag,
    SessionStatus,
    SignalRef,
    SignalWindow,
    Tenant,
    Utterance,
    Wearer,
)
from srv.migrate import (
    MIGRATIONS_DIR,
    Migration,
    apply_pending,
    rollback,
)
from srv.store import RevokedToken, Store, StoredState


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

    def rollback(
        self, steps: int = 1, migrations_dir: Path = MIGRATIONS_DIR
    ) -> tuple[Migration, ...]:
        """Roll back the ``steps`` most recently applied migrations."""
        return rollback(self._conn, migrations_dir, steps=steps)

    # -- org rows --------------------------------------------------

    def put_tenant(self, t: Tenant) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tenants (id, slug, display_name, created_at)"
                " VALUES (%s, %s, %s, %s)",
                (t.id, t.slug, t.display_name, t.created_at),
            )

    def get_tenant(self, tenant_id: str) -> Tenant | None:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT id, slug, display_name, created_at"
                " FROM tenants WHERE id = %s",
                (tenant_id,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return Tenant(
            id=row[0], slug=row[1],
            display_name=row[2], created_at=row[3],
        )

    def list_tenants(self) -> tuple[Tenant, ...]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT id, slug, display_name, created_at"
                " FROM tenants ORDER BY id"
            )
            rows = cur.fetchall()
        return tuple(
            Tenant(
                id=r[0], slug=r[1],
                display_name=r[2], created_at=r[3],
            )
            for r in rows
        )

    def put_wearer(self, w: Wearer) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO wearers"
                " (id, tenant_id, external_ref, display_name)"
                " VALUES (%s, %s, %s, %s)",
                (w.id, w.tenant_id, w.external_ref, w.display_name),
            )

    def get_wearer(self, wearer_id: str) -> Wearer | None:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT id, tenant_id, external_ref, display_name"
                " FROM wearers WHERE id = %s",
                (wearer_id,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return Wearer(
            id=row[0], tenant_id=row[1],
            external_ref=row[2], display_name=row[3],
        )

    def list_wearers(
        self, tenant_id: str | None = None
    ) -> tuple[Wearer, ...]:
        with self._conn.cursor() as cur:
            if tenant_id is None:
                cur.execute(
                    "SELECT id, tenant_id, external_ref, display_name"
                    " FROM wearers ORDER BY id"
                )
            else:
                cur.execute(
                    "SELECT id, tenant_id, external_ref, display_name"
                    " FROM wearers WHERE tenant_id = %s ORDER BY id",
                    (tenant_id,),
                )
            rows = cur.fetchall()
        return tuple(
            Wearer(
                id=r[0], tenant_id=r[1],
                external_ref=r[2], display_name=r[3],
            )
            for r in rows
        )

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

    def put_inquiry(self, q: PartnerInquiry) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO partner_inquiries"
                " (id, name, organization, email, interest, message,"
                "  created_at)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (q.id, q.name, q.organization, q.email, q.interest.value,
                 q.message, q.created_at),
            )

    def list_inquiries(self) -> tuple[PartnerInquiry, ...]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, organization, email, interest, message,"
                " created_at FROM partner_inquiries ORDER BY created_at"
            )
            rows = cur.fetchall()
        return tuple(
            PartnerInquiry(
                id=r[0], name=r[1], organization=r[2], email=r[3],
                interest=InquiryKind(r[4]), message=r[5], created_at=r[6],
            )
            for r in rows
        )

    def put_revocation(self, rev: RevokedToken) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO revoked_caller_tokens"
                " (token_sha256, actor, revoked_at, revoked_by, reason)"
                " VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (token_sha256) DO NOTHING",
                (rev.token_sha256, rev.actor, rev.revoked_at,
                 rev.revoked_by, rev.reason),
            )

    def is_token_revoked(self, token_sha256: str) -> bool:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM revoked_caller_tokens"
                " WHERE token_sha256 = %s",
                (token_sha256,),
            )
            return cur.fetchone() is not None

    def list_revocations(self) -> tuple[RevokedToken, ...]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT token_sha256, actor, revoked_at, revoked_by,"
                " reason FROM revoked_caller_tokens ORDER BY revoked_at"
            )
            return tuple(RevokedToken(*r) for r in cur.fetchall())

    def delete_tenant(self, tenant_id: str) -> dict[str, int]:
        """Ordered cascade in one transaction — children of sessions
        (channel_specs, signal_refs, decoder_metrics) cascade via FK.
        audit_events are never touched (chain integrity)."""
        counts: dict[str, int] = {}
        with self._conn.transaction(), self._conn.cursor() as cur:
            for key, sql in (
                ("calibration_rounds",
                 "DELETE FROM calibration_rounds WHERE tenant_id = %s"),
                ("reports",
                 "DELETE FROM decode_reports WHERE tenant_id = %s"),
                ("utterances",
                 "DELETE FROM utterances WHERE tenant_id = %s"),
                ("sessions",
                 "DELETE FROM capture_sessions WHERE tenant_id = %s"),
                ("devices",
                 "DELETE FROM devices WHERE tenant_id = %s"),
                ("wearers",
                 "DELETE FROM wearers WHERE tenant_id = %s"),
                ("tenants",
                 "DELETE FROM tenants WHERE id = %s"),
            ):
                cur.execute(sql, (tenant_id,))
                if cur.rowcount:
                    counts[key] = cur.rowcount
        return counts

    def delete_wearer(self, wearer_id: str) -> dict[str, int]:
        """Data-subject erasure: the wearer's session subtree, their
        calibration rounds, then the wearer row — one transaction."""
        counts: dict[str, int] = {}
        with self._conn.transaction(), self._conn.cursor() as cur:
            for key, sql in (
                ("calibration_rounds",
                 "DELETE FROM calibration_rounds WHERE wearer_id = %s"),
                ("reports",
                 ("DELETE FROM decode_reports WHERE session_id IN"
                  " (SELECT id FROM capture_sessions WHERE wearer_id = %s)")),
                ("utterances",
                 ("DELETE FROM utterances WHERE session_id IN"
                  " (SELECT id FROM capture_sessions WHERE wearer_id = %s)")),
                ("sessions",
                 "DELETE FROM capture_sessions WHERE wearer_id = %s"),
                ("wearers",
                 "DELETE FROM wearers WHERE id = %s"),
            ):
                cur.execute(sql, (wearer_id,))
                if cur.rowcount:
                    counts[key] = cur.rowcount
        return counts

    def delete_inquiry(self, inquiry_id: str) -> bool:
        with self._conn.cursor() as cur:
            cur.execute(
                "DELETE FROM partner_inquiries WHERE id = %s",
                (inquiry_id,),
            )
            return int(cur.rowcount) > 0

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
