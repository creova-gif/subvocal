"""Contract tests for the hash-chained audit log (Day 2)."""
import json
import unittest

from src.audit import GENESIS_DIGEST, AuditEvent, AuditLog
from src.schemas import SchemaError


def append(log: AuditLog, action: str, seq_hint: int = 0) -> AuditEvent:
    return log.append(
        at=f"2026-12-26T10:00:0{seq_hint}Z",
        actor="system",
        action=action,
        entity_type="CaptureSession",
        entity_id="sess-1",
        tenant_id="t-1",
        payload={"k": "v"},
    )


class TestAuditLog(unittest.TestCase):
    def test_genesis_and_chain(self):
        log = AuditLog()
        self.assertIsNone(log.head)
        e0 = append(log, "a")
        self.assertEqual(e0.seq, 0)
        self.assertEqual(e0.prev_digest, GENESIS_DIGEST)
        e1 = append(log, "b", 1)
        self.assertEqual(e1.prev_digest, e0.digest)
        self.assertTrue(log.verify())

    def test_digest_commits_to_fields(self):
        a = AuditLog()
        b = AuditLog()
        append(a, "x")
        append(b, "y")  # different action -> different digest
        self.assertNotEqual(a.head.digest, b.head.digest)

    def test_verify_detects_tampered_event(self):
        log = AuditLog()
        e0 = append(log, "a")
        append(log, "b", 1)
        forged = AuditEvent(
            seq=e0.seq, at=e0.at, actor=e0.actor, action="forged",
            entity_type=e0.entity_type, entity_id=e0.entity_id,
            tenant_id=e0.tenant_id, payload=e0.payload,
            prev_digest=e0.prev_digest, digest=e0.digest,
        )
        log._events[0] = forged
        self.assertFalse(log.verify())

    def test_verify_detects_dropped_event(self):
        log = AuditLog()
        append(log, "a")
        append(log, "b", 1)
        append(log, "c", 2)
        del log._events[1]
        self.assertFalse(log.verify())

    def test_round_trip_portable(self):
        log = AuditLog()
        for i in range(3):
            append(log, f"action-{i}", i)
        restored = AuditLog.from_bytes(log.to_bytes())
        self.assertEqual(list(restored), list(log))
        self.assertTrue(restored.verify())

    def test_from_bytes_rejects_broken_chain(self):
        log = AuditLog()
        append(log, "a")
        append(log, "b", 1)
        raw = json.loads(log.to_bytes().decode())
        # Forge the head digest's first hex digit — link + hash both fail.
        raw[1]["digest"] = ("0" if raw[1]["digest"][0] != "0" else "1") + raw[1]["digest"][1:]
        with self.assertRaises(SchemaError):
            AuditLog.from_bytes(json.dumps(raw).encode())


if __name__ == "__main__":
    unittest.main()
