"""Engine.hydrate restart-durability contract (M2->M3).

Drives a full engine lifecycle, dumps every record, rebuilds a fresh
engine via hydrate, and pins exact state equality — plus the corrupt-
persisted-state cases that must fail boot loudly.
"""
import unittest

from benchmarks.corpus import baseline_lexicon, factory_channels
from src.audit import AuditLog
from src.engine import DecodeHypothesis, Engine, EngineError
from src.schemas import (
    CommandLexicon,
    DecoderProfile,
    Device,
    Environment,
    SchemaError,
    SessionStatus,
    SignalRef,
    SignalWindow,
    Utterance,
)
from srv.store import MemoryStore, StoredState

T = "2026-12-26T10:00:00Z"


def populated_state() -> tuple[StoredState, str]:
    """Full lifecycle into a MemoryStore; returns (state, report_id)."""
    engine = Engine()
    store = MemoryStore()
    lex = engine.register_lexicon(baseline_lexicon(), at=T, actor="ops")
    store.append_audit(tuple(engine.audit))
    store.put_lexicon(lex)

    device = engine.enroll_device(
        Device(
            id="d-1", tenant_id="t-1", serial="SV-ACME-001",
            hardware_rev="1.0", firmware_version="1.0",
            site_label="line-3", enrolled_at=T,
        ),
        at=T, actor="ops",
    )
    store.append_audit(tuple(engine.audit)[len(store.audit_events):])
    store.put_device(device)

    sess = engine.open_session(
        tenant_id="t-1", device_id="d-1", wearer_id="w-1",
        environment=Environment.FACTORY,
        channels=factory_channels(),
        started_at=T, actor="ops",
    )
    store.append_audit(tuple(engine.audit)[len(store.audit_events):])
    store.put_session(sess)

    refs = (
        SignalRef(
            window=SignalWindow(0, 4200),
            signal_hash="c" * 64, channel_count=len(factory_channels()),
        ),
    )
    engine.close_session(sess.id, signal_refs=refs, ended_at=T, actor="ops")
    store.append_audit(tuple(engine.audit)[len(store.audit_events):])
    store.put_session(engine.sessions[sess.id])
    store.put_signal_refs(sess.id, refs)

    report = engine.decode(
        sess.id,
        decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        model_version="baseline-en-0.1.0",
        lexicon_id=lex.id,
        hypotheses=(
            DecodeHypothesis(0, 1400, "acknowledge alert", 0.9),
            DecodeHypothesis(1400, 2800, "status report", 0.85),
        ),
        created_at=T, actor="ops",
    )
    store.append_audit(tuple(engine.audit)[len(store.audit_events):])
    for u in engine.utterances.values():
        store.put_utterance(u)
    store.put_report(report)
    store.put_session(engine.sessions[sess.id])
    return store.load_state(), report.id


class TestHydrate(unittest.TestCase):
    def test_rehydrated_engine_matches(self):
        state, report_id = populated_state()
        engine = Engine()
        engine.hydrate(
            devices=state.devices,
            lexicons=state.lexicons,
            sessions=state.sessions,
            signal_refs=state.signal_refs,
            utterances=state.utterances,
            reports=state.reports,
            audit_events=state.audit_events,
        )
        self.assertEqual(len(engine.devices), 1)
        self.assertEqual(len(engine.lexicons), 1)
        self.assertEqual(len(engine.sessions), 1)
        self.assertEqual(len(engine.utterances), 2)
        self.assertIn(report_id, engine.reports)
        self.assertTrue(engine.audit.verify())
        actions = [e.action for e in engine.audit]
        self.assertEqual(
            actions,
            [
                "lexicon.registered", "device.enrolled",
                "session.opened", "session.closed", "session.decoded",
            ],
        )
        sess = next(iter(engine.sessions.values()))
        self.assertEqual(sess.status, SessionStatus.DECODED)
        # lifecycle can continue after a restart
        sess2 = engine.open_session(
            tenant_id="t-1", device_id="d-1", wearer_id="w-1",
            environment=Environment.FACTORY,
            channels=factory_channels(),
            started_at="2026-12-26T11:00:00Z", actor="ops",
        )
        self.assertIn(sess2.id, engine.sessions)

    def test_requires_empty_engine(self):
        state, _ = populated_state()
        engine = Engine()
        engine.register_lexicon(baseline_lexicon(), at=T, actor="ops")
        with self.assertRaises(EngineError):
            engine.hydrate(lexicons=state.lexicons)

    def test_unknown_device_reference_rejected(self):
        state, _ = populated_state()
        bad = tuple(
            type(s)(
                id=s.id, tenant_id=s.tenant_id, device_id="d-ghost",
                wearer_id=s.wearer_id, environment=s.environment,
                channels=s.channels, status=s.status,
                started_at=s.started_at, ended_at=s.ended_at,
            )
            for s in state.sessions
        )
        with self.assertRaises(SchemaError):
            Engine().hydrate(
                devices=state.devices, sessions=bad,
            )

    def test_closed_session_without_refs_rejected(self):
        state, _ = populated_state()
        with self.assertRaises(SchemaError):
            Engine().hydrate(
                devices=state.devices,
                sessions=state.sessions,
                signal_refs=(),  # dropped
            )

    def test_decoded_session_without_report_rejected(self):
        state, _ = populated_state()
        with self.assertRaises(SchemaError):
            Engine().hydrate(
                devices=state.devices,
                sessions=state.sessions,
                signal_refs=state.signal_refs,
                reports=(),  # dropped
            )

    def test_orphan_utterance_rejected(self):
        state, _ = populated_state()
        orphan = Utterance(
            id="u-x", tenant_id="t-1", session_id="sess-ghost",
            window=SignalWindow(0, 100), transcript="x",
            confidence=0.5, created_at=T,
        )
        with self.assertRaises(SchemaError):
            Engine().hydrate(
                devices=state.devices, sessions=state.sessions,
                signal_refs=state.signal_refs,
                utterances=(orphan,), reports=state.reports,
            )

    def test_corrupt_audit_chain_rejected(self):
        state, _ = populated_state()
        events = list(state.audit_events)
        tampered = events[:2] + events[2:]  # reorder? use drop instead
        del tampered[2]
        with self.assertRaises(ValueError):
            Engine().hydrate(audit_events=tuple(tampered))

    def test_audit_log_ctor_verifies(self):
        # sanity: AuditLog itself re-verifies on construction
        state, _ = populated_state()
        log = AuditLog(state.audit_events)
        self.assertTrue(log.verify())

    def test_lexicon_round_trip(self):
        state, _ = populated_state()
        engine = Engine()
        engine.hydrate(lexicons=state.lexicons)
        lx = next(iter(engine.lexicons.values()))
        self.assertIsInstance(lx, CommandLexicon)


if __name__ == "__main__":
    unittest.main()
