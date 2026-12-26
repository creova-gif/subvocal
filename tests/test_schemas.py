"""Contract tests for subvocal core schemas (Day 1)."""
import dataclasses
import unittest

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
    SchemaError,
    SessionStatus,
    SignalRef,
    SignalWindow,
    Tenant,
    Utterance,
    Wearer,
    from_dict,
    to_dict,
)


def make_channels() -> tuple[ChannelSpec, ...]:
    return (
        ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=24.0, sample_rate_hz=1000),
        ChannelSpec(site=ElectrodeSite.SUPRAHYOID, gain=24.0, sample_rate_hz=1000),
    )


def make_session() -> CaptureSession:
    return CaptureSession(
        id="s-1",
        tenant_id="t-1",
        device_id="d-1",
        wearer_id="w-1",
        environment=Environment.FACTORY,
        channels=make_channels(),
        status=SessionStatus.CLOSED,
        started_at="2026-12-26T09:00:00Z",
        ended_at="2026-12-26T09:05:00Z",
    )


def make_utterance() -> Utterance:
    return Utterance(
        id="u-1",
        tenant_id="t-1",
        session_id="s-1",
        window=SignalWindow(start_ms=1200, end_ms=2600),
        transcript="acknowledge alert",
        confidence=0.82,
        command=CommandKind.ACKNOWLEDGE,
        created_at="2026-12-26T09:05:01Z",
    )


def make_report() -> DecodeReport:
    return DecodeReport(
        id="r-1",
        tenant_id="t-1",
        session_id="s-1",
        decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        model_version="baseline-en-0.1.0",
        metrics=(
            DecoderMetric(name="word_accuracy", value=0.70),
            DecoderMetric(name="latency_ms_p95", value=180.0),
        ),
        result_tag=ResultTag.SYNTHETIC,
        created_at="2026-12-26T09:05:02Z",
    )


class TestValueTypes(unittest.TestCase):
    def test_signal_window_bounds(self):
        with self.assertRaises(SchemaError):
            SignalWindow(start_ms=-1, end_ms=10)
        with self.assertRaises(SchemaError):
            SignalWindow(start_ms=10, end_ms=10)

    def test_channel_spec_bounds(self):
        with self.assertRaises(SchemaError):
            ChannelSpec(site=ElectrodeSite.PLATYSMA, gain=0.0, sample_rate_hz=1000)
        with self.assertRaises(SchemaError):
            ChannelSpec(site=ElectrodeSite.PLATYSMA, gain=24.0, sample_rate_hz=100)
        with self.assertRaises(SchemaError):
            ChannelSpec(site="neck", gain=24.0, sample_rate_hz=1000)


class TestRecords(unittest.TestCase):
    def test_tenant_requires_fields(self):
        with self.assertRaises(SchemaError):
            Tenant(id="", slug="acme", display_name="Acme", created_at="now")

    def test_device_requires_serial_and_firmware(self):
        with self.assertRaises(SchemaError):
            Device(
                id="d-1", tenant_id="t-1", serial=" ",
                hardware_rev="rev-c", firmware_version="1.4.2",
                site_label="line-3", enrolled_at="2026-12-26T00:00:00Z",
            )

    def test_session_requires_unique_channel_sites(self):
        dup = (
            ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=24.0, sample_rate_hz=1000),
            ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=16.0, sample_rate_hz=1000),
        )
        with self.assertRaises(SchemaError):
            CaptureSession(
                id="s-2", tenant_id="t-1", device_id="d-1", wearer_id="w-1",
                environment=Environment.CLINIC, channels=dup,
                status=SessionStatus.CAPTURING, started_at="2026-12-26T09:00:00Z",
            )

    def test_session_ended_before_started_rejected(self):
        with self.assertRaises(SchemaError):
            CaptureSession(
                id="s-3", tenant_id="t-1", device_id="d-1", wearer_id="w-1",
                environment=Environment.CLINIC, channels=make_channels(),
                status=SessionStatus.CLOSED,
                started_at="2026-12-26T09:05:00Z", ended_at="2026-12-26T09:00:00Z",
            )

    def test_signal_ref_stores_hash_only(self):
        ref = SignalRef(
            window=SignalWindow(0, 500), signal_hash="a" * 64, channel_count=2
        )
        self.assertFalse(hasattr(ref, "samples"))
        self.assertFalse(hasattr(ref, "frames"))
        with self.assertRaises(SchemaError):
            SignalRef(window=SignalWindow(0, 500), signal_hash="a" * 64, channel_count=0)

    def test_utterance_confidence_bounds(self):
        with self.assertRaises(SchemaError):
            Utterance(
                id="u-2", tenant_id="t-1", session_id="s-1",
                window=SignalWindow(0, 100), transcript="status",
                confidence=1.01,
            )

    def test_report_rejects_duplicate_metrics(self):
        with self.assertRaises(SchemaError):
            DecodeReport(
                id="r-2", tenant_id="t-1", session_id="s-1",
                decoder_profile=DecoderProfile.CALIBRATED_USER,
                model_version="cal-0.1.0",
                metrics=(
                    DecoderMetric(name="word_accuracy", value=0.7),
                    DecoderMetric(name="word_accuracy", value=0.8),
                ),
                result_tag=ResultTag.LABORATORY,
                created_at="2026-12-26T09:05:02Z",
            )

    def test_lexicon_contract(self):
        with self.assertRaises(SchemaError):
            CommandLexicon(
                id="lx-1", library_key="en/baseline-commands", version=1,
                language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
                commands=("status", "status"),
            )
        with self.assertRaises(SchemaError):
            CommandLexicon(
                id="lx-2", library_key="en/baseline-commands", version=0,
                language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
                commands=("status",),
            )

    def test_records_are_frozen(self):
        s = make_session()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            s.status = SessionStatus.DISCARDED  # type: ignore[misc]


class TestSerialization(unittest.TestCase):
    def round_trip(self, record):
        self.assertEqual(from_dict(to_dict(record)), record)

    def test_round_trip_all_record_types(self):
        records = [
            Tenant(id="t-1", slug="acme", display_name="Acme", created_at="2026-12-26T00:00:00Z"),
            Device(
                id="d-1", tenant_id="t-1", serial="SN-0042", hardware_rev="rev-c",
                firmware_version="1.4.2", site_label="line-3",
                enrolled_at="2026-12-26T00:00:00Z",
            ),
            Wearer(id="w-1", tenant_id="t-1", external_ref="mrn:8842", display_name="J Doe"),
            make_session(),
            make_utterance(),
            make_report(),
            CommandLexicon(
                id="lx-1", library_key="en/baseline-commands", version=1,
                language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
                commands=("acknowledge", "status", "repeat", "help"),
                result_tag=ResultTag.SYNTHETIC,
            ),
        ]
        for r in records:
            with self.subTest(type=type(r).__name__):
                self.round_trip(r)

    def test_utterance_optional_command_round_trip(self):
        u = Utterance(
            id="u-9", tenant_id="t-1", session_id="s-1",
            window=SignalWindow(0, 100), transcript="free dictation",
            confidence=0.5, command=None,
        )
        self.assertEqual(from_dict(to_dict(u)), u)

    def test_from_dict_rejects_unknown_type(self):
        with self.assertRaises(SchemaError):
            from_dict({"type": "Nope", "id": "x"})

    def test_from_dict_rejects_missing_field(self):
        d = to_dict(make_session())
        d.pop("device_id")
        with self.assertRaises(SchemaError):
            from_dict(d)


if __name__ == "__main__":
    unittest.main()
