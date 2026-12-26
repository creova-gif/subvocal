"""Tamper-evident audit log for subvocal.

THREAT_MODEL.md requires deterministic verification gates on high-stakes
actions. Every state transition in the engine appends an ``AuditEvent``
to a hash chain: each event's ``digest`` commits to its own fields plus
the previous event's digest, so rewriting history breaks verification.

The log is append-only in memory and exports to the same canonical JSON
as tenant exports, so audit trails are portable and attestable.
"""
import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from .schemas import SchemaError

GENESIS_DIGEST = "0" * 64


def _canonical(obj: Any) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


@dataclass(frozen=True)
class AuditEvent:
    """One committed, hash-chained audit entry."""

    seq: int
    at: str
    actor: str
    action: str
    entity_type: str
    entity_id: str
    tenant_id: str
    payload: tuple[tuple[str, str], ...]
    prev_digest: str
    digest: str

    def body(self) -> dict[str, Any]:
        """Everything the digest commits to (digest itself excluded)."""
        return {
            "seq": self.seq,
            "at": self.at,
            "actor": self.actor,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "tenant_id": self.tenant_id,
            "payload": dict(self.payload),
            "prev_digest": self.prev_digest,
        }


def _digest_of(body: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(body)).hexdigest()


class AuditLog:
    """Append-only hash-chained log. Timestamps are caller-supplied."""

    def __init__(self, events: Iterable[AuditEvent] = ()) -> None:
        self._events: list[AuditEvent] = list(events)
        self._verify(self._events)

    def __iter__(self) -> Iterator[AuditEvent]:
        return iter(self._events)

    def __len__(self) -> int:
        return len(self._events)

    @property
    def head(self) -> AuditEvent | None:
        return self._events[-1] if self._events else None

    def append(
        self,
        *,
        at: str,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str,
        tenant_id: str,
        payload: dict[str, str] | None = None,
    ) -> AuditEvent:
        prev = self._events[-1].digest if self._events else GENESIS_DIGEST
        seq = len(self._events)
        body: dict[str, Any] = {
            "seq": seq,
            "at": at,
            "actor": actor,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "tenant_id": tenant_id,
            "payload": payload or {},
            "prev_digest": prev,
        }
        event = AuditEvent(
            seq=seq,
            at=at,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            tenant_id=tenant_id,
            payload=tuple(sorted((payload or {}).items())),
            prev_digest=prev,
            digest=_digest_of(body),
        )
        self._events.append(event)
        return event

    def verify(self) -> bool:
        """Re-walk the chain; True iff every digest and link is intact."""
        try:
            self._verify(self._events)
        except SchemaError:
            return False
        return True

    @staticmethod
    def _verify(events: list[AuditEvent]) -> None:
        prev = GENESIS_DIGEST
        for i, e in enumerate(events):
            if e.seq != i:
                raise SchemaError(f"audit seq gap at index {i}: got {e.seq}")
            if e.prev_digest != prev:
                raise SchemaError(f"audit chain broken at seq {e.seq}")
            if e.digest != _digest_of(e.body()):
                raise SchemaError(f"audit digest mismatch at seq {e.seq}")
            prev = e.digest

    def to_bytes(self) -> bytes:
        return _canonical([e.body() | {"digest": e.digest} for e in self._events])

    @classmethod
    def from_bytes(cls, data: bytes) -> "AuditLog":
        """Parse a previously exported log, verifying the full chain."""
        raw = json.loads(data.decode("utf-8"))
        events = [
            AuditEvent(
                seq=e["seq"],
                at=e["at"],
                actor=e["actor"],
                action=e["action"],
                entity_type=e["entity_type"],
                entity_id=e["entity_id"],
                tenant_id=e["tenant_id"],
                payload=tuple(sorted(e["payload"].items())),
                prev_digest=e["prev_digest"],
                digest=e["digest"],
            )
            for e in raw
        ]
        return cls(events)
