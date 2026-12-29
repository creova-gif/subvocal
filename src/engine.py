"""Primary execution engine for subvocal (Day 2).

Deterministic, in-memory state machine for the silent-command loop:
enroll a device → open a capture session → close it with hash-referenced
signal windows → decode hypotheses into utterances and a metric report.

Every state transition commits to the ``AuditLog`` (THREAT_MODEL.md
deterministic verification gates). Ids are content-derived via
``stable_id`` so identical inputs reproduce identical state — the same
determinism that powers portable exports.

The baseline command classifier is intentionally simple and fully
deterministic: a normalized transcript is mapped to a ``CommandKind``
by a fixed first-token table (emergency > navigate > acknowledge >
query > dictate). Transcripts matching no rule stay unclassified and
count against command coverage. Learned decoding — transfer-learning
models, per-user calibration — belongs to the eval/ee layer (Day 3+).
"""
import dataclasses
import hashlib
import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .audit import AuditEvent, AuditLog
from .schemas import (
    CaptureSession,
    ChannelSpec,
    CommandKind,
    CommandLexicon,
    DecodeReport,
    DecoderMetric,
    DecoderProfile,
    Device,
    Environment,
    ResultTag,
    SchemaError,
    SessionStatus,
    SignalRef,
    SignalWindow,
    Utterance,
)


class EngineError(Exception):
    """Raised when an operation violates the session lifecycle."""


def stable_id(prefix: str, *parts: Any) -> str:
    """Deterministic content-derived id: ``<prefix>_<sha256[:16]>``."""
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\x00")
    return f"{prefix}_{h.hexdigest()[:16]}"


@dataclass(frozen=True)
class DecodeHypothesis:
    """Decoder output for one signal window, pre-commitment. Produced by
    whatever front-end decoder ran (baseline DSP, edge model); the engine
    validates it and owns commitment to ``Utterance`` records."""

    window_start_ms: int
    window_end_ms: int
    transcript: str
    confidence: float


# First-token classification table for the baseline silent-command
# vocabulary. Order is precedence: emergency outranks everything.
_EMERGENCY_TOKENS = ("emergency", "mayday", "sos", "help")
_NAVIGATE_VERBS = ("go", "open", "back", "next", "previous", "scroll")
_ACKNOWLEDGE_TOKENS = ("acknowledge", "ack", "confirm", "dismiss", "cancel")
_QUERY_TOKENS = ("status", "what", "when", "where", "who", "repeat", "read")
_DICTATE_TOKENS = ("dictate", "note", "transcribe")


def classify_command(transcript: str) -> CommandKind | None:
    """Map a normalized transcript to a ``CommandKind`` via the
    deterministic first-token table, or ``None`` when no rule matches
    (free-form speech outside the command vocabulary)."""
    tokens = transcript.strip().lower().split()
    if not tokens:
        return None
    first = tokens[0]
    if first in _EMERGENCY_TOKENS:
        return CommandKind.EMERGENCY
    if first in _NAVIGATE_VERBS:
        return CommandKind.NAVIGATE
    if first in _ACKNOWLEDGE_TOKENS:
        return CommandKind.ACKNOWLEDGE
    if first in _QUERY_TOKENS:
        return CommandKind.QUERY
    if first in _DICTATE_TOKENS:
        return CommandKind.DICTATE
    return None


class Engine:
    """In-memory deterministic engine. Storage backends land later."""

    def __init__(self, audit: AuditLog | None = None) -> None:
        self.audit = audit or AuditLog()
        self.devices: dict[str, Device] = {}
        self.lexicons: dict[str, CommandLexicon] = {}
        self.sessions: dict[str, CaptureSession] = {}
        self.signal_refs: dict[str, tuple[SignalRef, ...]] = {}
        self.utterances: dict[str, Utterance] = {}
        self.reports: dict[str, DecodeReport] = {}

    def hydrate(
        self,
        *,
        devices: Iterable[Device] = (),
        lexicons: Iterable[CommandLexicon] = (),
        sessions: Iterable[CaptureSession] = (),
        signal_refs: Iterable[tuple[str, SignalRef]] = (),
        utterances: Iterable[Utterance] = (),
        reports: Iterable[DecodeReport] = (),
        audit_events: Iterable[AuditEvent] = (),
    ) -> None:
        """Restore persisted state on boot (restart durability).

        Loads records verbatim — statuses are trusted from storage,
        but referential and status consistency are enforced, and
        ``AuditLog`` re-verifies the full chain. Corrupt persisted
        state fails boot loudly rather than serving drifted state.
        """
        if (
            self.devices or self.lexicons or self.sessions
            or self.utterances or self.reports
        ):
            raise EngineError("hydrate requires an empty engine")
        device_ids = {d.id for d in devices}
        sess_by_id = {s.id: s for s in sessions}
        refs_by_sess: dict[str, list[SignalRef]] = {}
        for sess_id, ref in signal_refs:
            if sess_id not in sess_by_id:
                raise SchemaError(
                    f"signal_ref references unknown session {sess_id}"
                )
            refs_by_sess.setdefault(sess_id, []).append(ref)
        report_sessions = {r.session_id for r in reports}
        for s in sess_by_id.values():
            if s.device_id not in device_ids:
                raise SchemaError(
                    f"session {s.id} references unknown device {s.device_id}"
                )
            if s.status in (SessionStatus.CLOSED, SessionStatus.DECODED) \
                    and not refs_by_sess.get(s.id):
                raise SchemaError(
                    f"session {s.id} is {s.status.value} with no signal refs"
                )
            if s.status is SessionStatus.DECODED and s.id not in report_sessions:
                raise SchemaError(
                    f"session {s.id} is decoded with no report"
                )
        for u in utterances:
            if u.session_id not in sess_by_id:
                raise SchemaError(
                    f"utterance {u.id} references unknown session "
                    f"{u.session_id}"
                )
        for r in reports:
            if r.session_id not in sess_by_id:
                raise SchemaError(
                    f"report {r.id} references unknown session {r.session_id}"
                )
        self.audit = AuditLog(audit_events)
        self.devices = {d.id: d for d in devices}
        self.lexicons = {lx.id: lx for lx in lexicons}
        self.sessions = sess_by_id
        self.signal_refs = {
            k: tuple(v) for k, v in refs_by_sess.items()
        }
        self.utterances = {u.id: u for u in utterances}
        self.reports = {r.id: r for r in reports}

    def enroll_device(self, device: Device, *, at: str, actor: str) -> Device:
        existing = self.devices.get(device.id)
        if existing is not None:
            if existing != device:
                raise EngineError(
                    f"device id {device.id} already enrolled with different content"
                )
            return existing
        for d in self.devices.values():
            if d.serial == device.serial:
                raise EngineError(
                    f"device serial {device.serial!r} already enrolled as {d.id}"
                )
        self.devices[device.id] = device
        self.audit.append(
            at=at,
            actor=actor,
            action="device.enrolled",
            entity_type="Device",
            entity_id=device.id,
            tenant_id=device.tenant_id,
            payload={
                "serial": device.serial,
                "hardware_rev": device.hardware_rev,
                "firmware_version": device.firmware_version,
            },
        )
        return device

    def register_lexicon(
        self, lexicon: CommandLexicon, *, at: str, actor: str
    ) -> CommandLexicon:
        existing = self.lexicons.get(lexicon.id)
        if existing is not None:
            if existing != lexicon:
                raise EngineError(
                    f"lexicon id {lexicon.id} already registered with different content"
                )
            return existing
        for lx in self.lexicons.values():
            if (lx.library_key, lx.version) == (lexicon.library_key, lexicon.version):
                raise EngineError(
                    f"library_key {lexicon.library_key} v{lexicon.version} "
                    f"already registered as {lx.id}"
                )
        self.lexicons[lexicon.id] = lexicon
        self.audit.append(
            at=at,
            actor=actor,
            action="lexicon.registered",
            entity_type="CommandLexicon",
            entity_id=lexicon.id,
            tenant_id="",
            payload={
                "library_key": lexicon.library_key,
                "version": str(lexicon.version),
                "language": lexicon.language,
                "decoder_profile": lexicon.decoder_profile.value,
                "command_count": str(len(lexicon.commands)),
            },
        )
        return lexicon

    def open_session(
        self,
        *,
        tenant_id: str,
        device_id: str,
        wearer_id: str,
        environment: Environment,
        channels: tuple[ChannelSpec, ...],
        started_at: str,
        actor: str,
    ) -> CaptureSession:
        device = self.devices.get(device_id)
        if device is None:
            raise EngineError(f"unknown device {device_id}")
        if device.tenant_id != tenant_id:
            raise EngineError(
                f"device {device_id} belongs to tenant {device.tenant_id!r}, "
                f"not {tenant_id!r} — isolation violation"
            )
        sid = stable_id("sess", tenant_id, device_id, wearer_id, started_at)
        if sid in self.sessions:
            raise EngineError(f"duplicate session {sid}")
        session = CaptureSession(
            id=sid,
            tenant_id=tenant_id,
            device_id=device_id,
            wearer_id=wearer_id,
            environment=environment,
            channels=channels,
            status=SessionStatus.CAPTURING,
            started_at=started_at,
        )
        self.sessions[sid] = session
        self.audit.append(
            at=started_at,
            actor=actor,
            action="session.opened",
            entity_type="CaptureSession",
            entity_id=sid,
            tenant_id=tenant_id,
            payload={
                "device_id": device_id,
                "wearer_id": wearer_id,
                "environment": environment.value,
                "channels": str(len(channels)),
            },
        )
        return session

    def close_session(
        self,
        session_id: str,
        *,
        signal_refs: tuple[SignalRef, ...],
        ended_at: str,
        actor: str,
    ) -> CaptureSession:
        session = self._require_session(session_id)
        if session.status is not SessionStatus.CAPTURING:
            raise EngineError(
                f"session {session_id} is {session.status.value}, cannot close"
            )
        if not signal_refs:
            raise EngineError("cannot close a session with no signal windows")
        for ref in signal_refs:
            if ref.channel_count > len(session.channels):
                raise EngineError(
                    f"signal window claims {ref.channel_count} channels; session "
                    f"layout has {len(session.channels)}"
                )
        session = dataclasses.replace(
            session, status=SessionStatus.CLOSED, ended_at=ended_at
        )
        self.sessions[session_id] = session
        self.signal_refs[session_id] = signal_refs
        self.audit.append(
            at=ended_at,
            actor=actor,
            action="session.closed",
            entity_type="CaptureSession",
            entity_id=session_id,
            tenant_id=session.tenant_id,
            payload={
                "ended_at": ended_at,
                "signal_windows": str(len(signal_refs)),
                "captured_ms": str(sum(r.window.end_ms for r in signal_refs)),
            },
        )
        return session

    def decode(
        self,
        session_id: str,
        *,
        decoder_profile: DecoderProfile,
        model_version: str,
        lexicon_id: str,
        hypotheses: tuple[DecodeHypothesis, ...],
        created_at: str,
        actor: str,
        result_tag: ResultTag = ResultTag.SYNTHETIC,
    ) -> DecodeReport:
        session = self._require_session(session_id)
        if session.status is not SessionStatus.CLOSED:
            raise EngineError(
                f"session {session_id} is {session.status.value}, cannot decode"
            )
        lexicon = self.lexicons.get(lexicon_id)
        if lexicon is None:
            raise EngineError(f"unknown lexicon {lexicon_id}")
        utterances: list[Utterance] = []
        for i, h in enumerate(hypotheses):
            uid = stable_id(
                "utt", session_id, i, h.window_start_ms, h.window_end_ms,
                h.transcript,
            )
            try:
                utterances.append(
                    Utterance(
                        id=uid,
                        tenant_id=session.tenant_id,
                        session_id=session_id,
                        window=SignalWindow(h.window_start_ms, h.window_end_ms),
                        transcript=h.transcript,
                        confidence=h.confidence,
                        command=classify_command(h.transcript),
                        created_at=created_at,
                    )
                )
            except SchemaError as e:
                raise EngineError(f"hypothesis {i} rejected: {e}") from e
        for u in utterances:
            self.utterances[u.id] = u

        total = len(utterances)
        classified = tuple(u.id for u in utterances if u.command is not None)
        in_lexicon = tuple(
            u.id
            for u in utterances
            if u.transcript.strip().lower() in lexicon.commands
        )
        rid = stable_id(
            "drep", session_id, decoder_profile.value, model_version, created_at
        )
        report = DecodeReport(
            id=rid,
            tenant_id=session.tenant_id,
            session_id=session_id,
            decoder_profile=decoder_profile,
            model_version=model_version,
            metrics=(
                DecoderMetric(
                    name="utterance_count",
                    value=float(total),
                    evidence=tuple(u.id for u in utterances),
                ),
                DecoderMetric(
                    name="mean_confidence",
                    value=(
                        math.fsum(u.confidence for u in utterances) / total
                        if total
                        else 0.0
                    ),
                ),
                DecoderMetric(
                    name="command_coverage",
                    value=len(classified) / total if total else 0.0,
                    evidence=classified,
                ),
                DecoderMetric(
                    name="lexicon_coverage",
                    value=len(in_lexicon) / total if total else 0.0,
                    evidence=in_lexicon,
                ),
            ),
            result_tag=result_tag,
            created_at=created_at,
        )
        self.reports[rid] = report
        self.sessions[session_id] = dataclasses.replace(
            session, status=SessionStatus.DECODED
        )
        self.audit.append(
            at=created_at,
            actor=actor,
            action="session.decoded",
            entity_type="DecodeReport",
            entity_id=rid,
            tenant_id=session.tenant_id,
            payload={
                "session_id": session_id,
                "decoder_profile": decoder_profile.value,
                "model_version": model_version,
                "lexicon_id": lexicon_id,
                "result_tag": result_tag.value,
                "utterances": str(total),
                "command_coverage": f"{len(classified)}/{total}",
            },
        )
        return report

    def _require_session(self, session_id: str) -> CaptureSession:
        try:
            return self.sessions[session_id]
        except KeyError:
            raise EngineError(f"unknown session {session_id}") from None
