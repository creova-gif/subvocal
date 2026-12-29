"""Persistence port for the subvocal service layer (M2->M3).

The engine is deliberately in-memory and pure (ADR-003); this module
defines the write-through boundary that a service wraps around it. Two
implementations exist:

- ``MemoryStore`` — stdlib-only, used by the dev API and tests.
- ``srv.pgstore.PostgresStore`` — psycopg-backed, mirrors
  ``db/schema.sql`` (optional ``psycopg`` dependency).

Org scaffolding rows (tenants/wearers) are store-side state: the
engine never models them, but the API enforces their existence at
session open on every backend — matching the Postgres FK posture
(ADR-013). ``db/seed_demo.sql`` still covers seed provisioning.
"""
from dataclasses import dataclass
from typing import NamedTuple, Protocol

from ee.calibration import CalibrationRound
from src.audit import AuditEvent
from src.schemas import (
    CaptureSession,
    CommandLexicon,
    DecodeReport,
    Device,
    PartnerInquiry,
    SignalRef,
    Tenant,
    Utterance,
    Wearer,
)


@dataclass(frozen=True)
class RevokedToken:
    """A revoked caller token, keyed by its SHA-256 digest (ADR-018).

    The digest is all the verify path needs — the raw token is never
    persisted, so a table dump hands an attacker nothing replayable.
    """

    token_sha256: str
    actor: str
    revoked_at: str
    revoked_by: str
    reason: str = ""


class StoredState(NamedTuple):
    """Everything the engine needs to come back after a restart."""

    devices: tuple[Device, ...]
    lexicons: tuple[CommandLexicon, ...]
    sessions: tuple[CaptureSession, ...]
    # (session_id, ref) pairs ordered by (session_id, ordinal)
    signal_refs: tuple[tuple[str, SignalRef], ...]
    utterances: tuple[Utterance, ...]
    reports: tuple[DecodeReport, ...]
    audit_events: tuple[AuditEvent, ...]


class Store(Protocol):
    """Write-through persistence for engine transitions."""

    def put_tenant(self, tenant: Tenant) -> None: ...

    def get_tenant(self, tenant_id: str) -> Tenant | None: ...

    def list_tenants(self) -> tuple[Tenant, ...]: ...

    def put_wearer(self, wearer: Wearer) -> None: ...

    def get_wearer(self, wearer_id: str) -> Wearer | None: ...

    def list_wearers(
        self, tenant_id: str | None = None
    ) -> tuple[Wearer, ...]: ...

    def put_device(self, device: Device) -> None: ...

    def put_lexicon(self, lexicon: CommandLexicon) -> None: ...

    def put_session(self, session: CaptureSession) -> None: ...

    def put_signal_refs(
        self, session_id: str, refs: tuple[SignalRef, ...]
    ) -> None: ...

    def put_utterance(self, utterance: Utterance) -> None: ...

    def put_report(self, report: DecodeReport) -> None: ...

    def put_inquiry(self, inquiry: PartnerInquiry) -> None: ...

    def list_inquiries(self) -> tuple[PartnerInquiry, ...]: ...

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None: ...

    def put_calibration_round(
        self,
        *,
        session_id: str,
        wearer_id: str,
        tenant_id: str,
        round: CalibrationRound,
        recorded_at: str,
    ) -> None:
        """Upsert one labeled round (wearer_id, index) — latest wins."""
        ...

    def list_calibration_rounds(
        self, wearer_id: str
    ) -> tuple[CalibrationRound, ...]:
        """All recorded rounds for a wearer, ordered by index."""
        ...

    def put_revocation(self, rev: RevokedToken) -> None:
        """Record a revoked caller token (idempotent on digest)."""
        ...

    def is_token_revoked(self, token_sha256: str) -> bool:
        """Whether this digest is on the revocation list."""
        ...

    def list_revocations(self) -> tuple[RevokedToken, ...]:
        """All revocations, oldest first (admin surface)."""
        ...

    def delete_tenant(self, tenant_id: str) -> dict[str, int]:
        """Cascade-remove every tenant-scoped row; returns per-kind
        counts for the audit payload. ``audit_events`` are NOT touched —
        the hash chain is the integrity spine (offboarding erases
        content, never evidence)."""
        ...

    def delete_wearer(self, wearer_id: str) -> dict[str, int]:
        """Erase a wearer + their session subtree — the data-subject
        erasure path. Same audit-chain preservation rule."""
        ...

    def delete_inquiry(self, inquiry_id: str) -> bool:
        """Erase one intake record (PII). False when the id is unknown."""
        ...

    def load_state(self) -> StoredState:
        """Full read for engine rehydration on boot."""
        ...


class MemoryStore:
    """In-process store — dev server + test double."""

    def __init__(self) -> None:
        self.tenants: dict[str, Tenant] = {}
        self.wearers: dict[str, Wearer] = {}
        self.devices: dict[str, Device] = {}
        self.lexicons: dict[str, CommandLexicon] = {}
        self.sessions: dict[str, CaptureSession] = {}
        self.signal_refs: dict[str, tuple[SignalRef, ...]] = {}
        self.utterances: dict[str, Utterance] = {}
        self.reports: dict[str, DecodeReport] = {}
        self.audit_events: list[AuditEvent] = []
        # (wearer_id, index) -> (round, session_id, tenant_id, recorded_at)
        self.inquiries: dict[str, PartnerInquiry] = {}
        self.calibration_rounds: dict[
            tuple[str, int], tuple[CalibrationRound, str, str, str]
        ] = {}
        self.revocations: dict[str, RevokedToken] = {}

    def put_tenant(self, tenant: Tenant) -> None:
        self.tenants[tenant.id] = tenant

    def get_tenant(self, tenant_id: str) -> Tenant | None:
        return self.tenants.get(tenant_id)

    def list_tenants(self) -> tuple[Tenant, ...]:
        return tuple(self.tenants.values())

    def put_wearer(self, wearer: Wearer) -> None:
        self.wearers[wearer.id] = wearer

    def get_wearer(self, wearer_id: str) -> Wearer | None:
        return self.wearers.get(wearer_id)

    def list_wearers(
        self, tenant_id: str | None = None
    ) -> tuple[Wearer, ...]:
        return tuple(
            w for w in self.wearers.values()
            if tenant_id is None or w.tenant_id == tenant_id
        )

    def put_device(self, device: Device) -> None:
        self.devices[device.id] = device

    def put_lexicon(self, lexicon: CommandLexicon) -> None:
        self.lexicons[lexicon.id] = lexicon

    def put_session(self, session: CaptureSession) -> None:
        self.sessions[session.id] = session

    def put_signal_refs(
        self, session_id: str, refs: tuple[SignalRef, ...]
    ) -> None:
        self.signal_refs[session_id] = refs

    def put_utterance(self, utterance: Utterance) -> None:
        self.utterances[utterance.id] = utterance

    def put_report(self, report: DecodeReport) -> None:
        self.reports[report.id] = report

    def put_inquiry(self, inquiry: PartnerInquiry) -> None:
        self.inquiries[inquiry.id] = inquiry

    def list_inquiries(self) -> tuple[PartnerInquiry, ...]:
        return tuple(
            sorted(self.inquiries.values(), key=lambda i: i.created_at)
        )

    def append_audit(self, events: tuple[AuditEvent, ...]) -> None:
        self.audit_events.extend(events)

    def put_calibration_round(
        self,
        *,
        session_id: str,
        wearer_id: str,
        tenant_id: str,
        round: CalibrationRound,
        recorded_at: str,
    ) -> None:
        self.calibration_rounds[(wearer_id, round.index)] = (
            round, session_id, tenant_id, recorded_at,
        )

    def list_calibration_rounds(
        self, wearer_id: str
    ) -> tuple[CalibrationRound, ...]:
        return tuple(
            r for (w, _), (r, _s, _t, _at) in
            sorted(self.calibration_rounds.items())
            if w == wearer_id
        )

    def put_revocation(self, rev: RevokedToken) -> None:
        self.revocations[rev.token_sha256] = rev

    def is_token_revoked(self, token_sha256: str) -> bool:
        return token_sha256 in self.revocations

    def list_revocations(self) -> tuple[RevokedToken, ...]:
        return tuple(
            sorted(
                self.revocations.values(), key=lambda r: r.revoked_at
            )
        )

    def _drop_sessions(self, sids: set[str]) -> dict[str, int]:
        """Pop sessions + their signal refs; returns counts."""
        counts = {"sessions": 0, "signal_refs": 0}
        for sid in sids:
            if self.sessions.pop(sid, None) is not None:
                counts["sessions"] += 1
            counts["signal_refs"] += len(self.signal_refs.pop(sid, ()))
        return counts

    def delete_tenant(self, tenant_id: str) -> dict[str, int]:
        sids = {
            s.id for s in self.sessions.values()
            if s.tenant_id == tenant_id
        }
        counts = self._drop_sessions(sids)
        counts["utterances"] = sum(
            1
            for u in tuple(self.utterances)
            if self.utterances[u].tenant_id == tenant_id
            and self.utterances.pop(u) is not None
        )
        counts["reports"] = sum(
            1
            for r in tuple(self.reports)
            if self.reports[r].tenant_id == tenant_id
            and self.reports.pop(r) is not None
        )
        counts["devices"] = sum(
            1
            for d in tuple(self.devices)
            if self.devices[d].tenant_id == tenant_id
            and self.devices.pop(d) is not None
        )
        counts["wearers"] = sum(
            1
            for w in tuple(self.wearers)
            if self.wearers[w].tenant_id == tenant_id
            and self.wearers.pop(w) is not None
        )
        counts["calibration_rounds"] = sum(
            1
            for k in tuple(self.calibration_rounds)
            if self.calibration_rounds[k][2] == tenant_id
            and self.calibration_rounds.pop(k) is not None
        )
        counts["tenants"] = int(self.tenants.pop(tenant_id, None) is not None)
        return {k: v for k, v in counts.items() if v}

    def delete_wearer(self, wearer_id: str) -> dict[str, int]:
        sids = {
            s.id for s in self.sessions.values()
            if s.wearer_id == wearer_id
        }
        counts = self._drop_sessions(sids)
        for coll in (self.utterances, self.reports):
            hits = [k for k, r in coll.items() if r.session_id in sids]
            key = "utterances" if coll is self.utterances else "reports"
            for k in hits:
                coll.pop(k)
            if hits:
                counts[key] = len(hits)
        rounds = [rk for rk in self.calibration_rounds if rk[0] == wearer_id]
        for rk in rounds:
            self.calibration_rounds.pop(rk)
        if rounds:
            counts["calibration_rounds"] = len(rounds)
        counts["wearers"] = int(self.wearers.pop(wearer_id, None) is not None)
        return {k: v for k, v in counts.items() if v}

    def delete_inquiry(self, inquiry_id: str) -> bool:
        return self.inquiries.pop(inquiry_id, None) is not None

    def load_state(self) -> StoredState:
        return StoredState(
            devices=tuple(self.devices.values()),
            lexicons=tuple(self.lexicons.values()),
            sessions=tuple(self.sessions.values()),
            signal_refs=tuple(
                (sid, ref)
                for sid, refs in self.signal_refs.items()
                for ref in refs
            ),
            utterances=tuple(self.utterances.values()),
            reports=tuple(self.reports.values()),
            audit_events=tuple(self.audit_events),
        )
