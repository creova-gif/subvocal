"""Contract tests for the deterministic engine lifecycle (Day 2)."""
import unittest

from src.engine import (
    DecodeHypothesis,
    Engine,
    EngineError,
    classify_command,
)
from src.schemas import (
    ChannelSpec,
    CommandKind,
    CommandLexicon,
    DecoderProfile,
    Device,
    ElectrodeSite,
    Environment,
    ResultTag,
    SessionStatus,
    SignalRef,
    SignalWindow,
)

T1 = "t-1"
ACTOR = "operator-1"
AT = "2026-12-26T10:00:00Z"

CHANNELS = (
    ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=24.0, sample_rate_hz=1000),
    ChannelSpec(site=ElectrodeSite.SUPRAHYOID, gain=24.0, sample_rate_hz=1000),
)

LEXICON = CommandLexicon(
    id="lx-1", library_key="en/baseline-commands", version=1,
    language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
    commands=("acknowledge alert", "status report", "go to bay 7", "emergency"),
)


def make_device(serial="SN-0042") -> Device:
    return Device(
        id="d-1", tenant_id=T1, serial=serial, hardware_rev="rev-c",
        firmware_version="1.4.2", site_label="line-3", enrolled_at=AT,
    )


def refs(n=2) -> tuple[SignalRef, ...]:
    return tuple(
        SignalRef(
            window=SignalWindow(i * 1000, (i + 1) * 1000),
            signal_hash=f"{i:064x}",
            channel_count=2,
        )
        for i in range(n)
    )


def hypotheses() -> tuple[DecodeHypothesis, ...]:
    return (
        DecodeHypothesis(1200, 2600, "acknowledge alert", 0.90),
        DecodeHypothesis(3000, 4400, "go to bay 7", 0.74),
        DecodeHypothesis(5000, 6200, "the sky is blue", 0.50),
    )


def make_engine() -> Engine:
    e = Engine()
    e.enroll_device(make_device(), at=AT, actor=ACTOR)
    e.register_lexicon(LEXICON, at=AT, actor=ACTOR)
    e.open_session(
        tenant_id=T1, device_id="d-1", wearer_id="w-1",
        environment=Environment.FACTORY, channels=CHANNELS,
        started_at=AT, actor=ACTOR,
    )
    return e


def session_id(e: Engine) -> str:
    return next(iter(e.sessions))


class TestEnrollment(unittest.TestCase):
    def test_enroll_dedupes_identical(self):
        e = Engine()
        d1 = e.enroll_device(make_device(), at=AT, actor=ACTOR)
        d2 = e.enroll_device(make_device(), at=AT, actor=ACTOR)
        self.assertIs(d1, d2)
        self.assertEqual(len(e.devices), 1)

    def test_enroll_rejects_conflicting_id(self):
        e = Engine()
        e.enroll_device(make_device(), at=AT, actor=ACTOR)
        with self.assertRaises(EngineError):
            e.enroll_device(make_device(serial="SN-9999"), at=AT, actor=ACTOR)

    def test_lexicon_dedupe_and_conflict(self):
        e = Engine()
        e.register_lexicon(LEXICON, at=AT, actor=ACTOR)
        self.assertIs(e.register_lexicon(LEXICON, at=AT, actor=ACTOR), LEXICON)
        clash = CommandLexicon(
            id="lx-2", library_key="en/baseline-commands", version=1,
            language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            commands=("other",),
        )
        with self.assertRaises(EngineError):
            e.register_lexicon(clash, at=AT, actor=ACTOR)


class TestSessionLifecycle(unittest.TestCase):
    def test_open_requires_enrolled_device(self):
        e = Engine()
        with self.assertRaises(EngineError):
            e.open_session(
                tenant_id=T1, device_id="ghost", wearer_id="w-1",
                environment=Environment.CLINIC, channels=CHANNELS,
                started_at=AT, actor=ACTOR,
            )

    def test_open_enforces_tenant_isolation(self):
        e = Engine()
        e.enroll_device(make_device(), at=AT, actor=ACTOR)
        with self.assertRaises(EngineError):
            e.open_session(
                tenant_id="t-2", device_id="d-1", wearer_id="w-1",
                environment=Environment.CLINIC, channels=CHANNELS,
                started_at=AT, actor=ACTOR,
            )

    def test_duplicate_session_rejected(self):
        e = make_engine()
        with self.assertRaises(EngineError):
            e.open_session(
                tenant_id=T1, device_id="d-1", wearer_id="w-1",
                environment=Environment.FACTORY, channels=CHANNELS,
                started_at=AT, actor=ACTOR,
            )

    def test_close_requires_capturing(self):
        e = make_engine()
        sid = session_id(e)
        e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        with self.assertRaises(EngineError):
            e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:06:00Z", actor=ACTOR)

    def test_close_rejects_empty_and_overwide_refs(self):
        e = make_engine()
        sid = session_id(e)
        with self.assertRaises(EngineError):
            e.close_session(sid, signal_refs=(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        wide = (SignalRef(window=SignalWindow(0, 500), signal_hash="a" * 64, channel_count=9),)
        with self.assertRaises(EngineError):
            e.close_session(sid, signal_refs=wide, ended_at="2026-12-26T10:05:00Z", actor=ACTOR)


class TestDecode(unittest.TestCase):
    def decoded(self):
        e = make_engine()
        sid = session_id(e)
        e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        report = e.decode(
            sid, decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version="baseline-en-0.1.0", lexicon_id="lx-1",
            hypotheses=hypotheses(), created_at="2026-12-26T10:06:00Z",
            actor=ACTOR,
        )
        return e, sid, report

    def test_decode_requires_closed(self):
        e = make_engine()
        with self.assertRaises(EngineError):
            e.decode(
                session_id(e), decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
                model_version="m", lexicon_id="lx-1", hypotheses=hypotheses(),
                created_at=AT, actor=ACTOR,
            )

    def test_status_transitions_and_report(self):
        e, sid, report = self.decoded()
        self.assertEqual(e.sessions[sid].status, SessionStatus.DECODED)
        self.assertEqual(report.session_id, sid)
        self.assertEqual(report.tenant_id, T1)
        self.assertIn(report.id, e.reports)

    def test_utterances_classified_deterministically(self):
        e, sid, _ = self.decoded()
        utts = [u for u in e.utterances.values() if u.session_id == sid]
        self.assertEqual(len(utts), 3)
        by_text = {u.transcript: u for u in utts}
        self.assertEqual(by_text["acknowledge alert"].command, CommandKind.ACKNOWLEDGE)
        self.assertEqual(by_text["go to bay 7"].command, CommandKind.NAVIGATE)
        self.assertIsNone(by_text["the sky is blue"].command)

    def test_report_metrics(self):
        _, _, report = self.decoded()
        metrics = {m.name: m for m in report.metrics}
        self.assertEqual(metrics["utterance_count"].value, 3.0)
        self.assertAlmostEqual(
            metrics["mean_confidence"].value, (0.90 + 0.74 + 0.50) / 3
        )
        # 2 of 3 transcripts classify; both are lexicon members too.
        self.assertAlmostEqual(metrics["command_coverage"].value, 2 / 3)
        self.assertAlmostEqual(metrics["lexicon_coverage"].value, 2 / 3)
        self.assertEqual(len(metrics["command_coverage"].evidence), 2)
        self.assertEqual(report.result_tag, ResultTag.SYNTHETIC)

    def test_decode_is_deterministic(self):
        e1, _, r1 = self.decoded()
        e2, _, r2 = self.decoded()
        self.assertEqual(r1.id, r2.id)
        self.assertEqual(e1.utterances, e2.utterances)
        self.assertEqual(e1.audit.to_bytes(), e2.audit.to_bytes())

    def test_empty_hypotheses_allowed(self):
        e = make_engine()
        sid = session_id(e)
        e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        report = e.decode(
            sid, decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version="m", lexicon_id="lx-1", hypotheses=(),
            created_at=AT, actor=ACTOR,
        )
        metrics = {m.name: m.value for m in report.metrics}
        self.assertEqual(metrics["utterance_count"], 0.0)
        self.assertEqual(metrics["command_coverage"], 0.0)

    def test_invalid_hypothesis_rejected_without_mutation(self):
        e = make_engine()
        sid = session_id(e)
        e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        bad = hypotheses() + (DecodeHypothesis(0, 100, "", 0.5),)
        with self.assertRaises(EngineError):
            e.decode(
                sid, decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
                model_version="m", lexicon_id="lx-1", hypotheses=bad,
                created_at=AT, actor=ACTOR,
            )
        # Failed decode must not commit partial utterances or report.
        self.assertEqual(
            [u for u in e.utterances.values() if u.session_id == sid], []
        )
        self.assertEqual(e.sessions[sid].status, SessionStatus.CLOSED)


class TestClassifier(unittest.TestCase):
    def test_table(self):
        cases = {
            "emergency": CommandKind.EMERGENCY,
            "HELP me": CommandKind.EMERGENCY,
            "go to bay 7": CommandKind.NAVIGATE,
            "open valve": CommandKind.NAVIGATE,
            "acknowledge alert": CommandKind.ACKNOWLEDGE,
            "confirm receipt": CommandKind.ACKNOWLEDGE,
            "status report": CommandKind.QUERY,
            "what is the pressure": CommandKind.QUERY,
            "dictate note to self": CommandKind.DICTATE,
            "the sky is blue": None,
            "": None,
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(classify_command(text), want)


class TestAuditIntegration(unittest.TestCase):
    def test_full_lifecycle_appends_verifiable_events(self):
        e = make_engine()
        sid = session_id(e)
        e.close_session(sid, signal_refs=refs(), ended_at="2026-12-26T10:05:00Z", actor=ACTOR)
        e.decode(
            sid, decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version="m", lexicon_id="lx-1", hypotheses=hypotheses(),
            created_at="2026-12-26T10:06:00Z", actor=ACTOR,
        )
        actions = [ev.action for ev in e.audit]
        self.assertEqual(
            actions,
            [
                "device.enrolled", "lexicon.registered", "session.opened",
                "session.closed", "session.decoded",
            ],
        )
        self.assertTrue(e.audit.verify())
        self.assertTrue(all(ev.actor == ACTOR for ev in e.audit))
        decoded = e.audit.head
        self.assertEqual(decoded.tenant_id, T1)


if __name__ == "__main__":
    unittest.main()
