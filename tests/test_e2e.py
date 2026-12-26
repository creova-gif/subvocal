"""End-to-end verification for subvocal (Day 5).

One run through the entire product loop: enterprise license → verified
language-pack install → device enroll → capture → decode → portable
export → audit verification → 5-round calibration → training-gate
enforcement.
"""
import unittest

from benchmarks.corpus import baseline_lexicon, factory_channels
from ee.calibration import CalibrationRound, calibrate
from ee.license import (
    Feature,
    Tier,
    issue_license,
    require_feature,
    verify_license,
)
from ee.packs import LanguagePack, install_pack
from ee.training import DataReuseError, TrainingConsent, assert_training_permitted
from src.engine import DecodeHypothesis, Engine
from src.export import ExportBundle, export_tenant
from src.schemas import (
    CommandKind,
    CommandLexicon,
    DecoderProfile,
    Device,
    Environment,
    ResultTag,
    SignalRef,
    SignalWindow,
    Tenant,
    Wearer,
)

SECRET = "-".join(("e2e", "vendor", "secret"))  # noqa: FLY002
T0 = "2026-12-26T09:00:00Z"


def spanish_pack() -> LanguagePack:
    return LanguagePack(
        key="ee/es-commands-e2e",
        language="es",
        verified_by="ling-review@subvocal",
        evidence="verified-against-200-labeled-es-utterances",
        lexicon=CommandLexicon(
            id="lx-es-e2e",
            library_key="ee/es-baseline-commands",
            version=1,
            language="es",
            decoder_profile=DecoderProfile.MULTILINGUAL_TRANSFER,
            commands=("confirmar alerta", "estado del tablero", "emergencia"),
            result_tag=ResultTag.LABORATORY,
        ),
    )


def calibration_rounds() -> tuple[CalibrationRound, ...]:
    rounds = []
    for i in range(1, 6):
        hyps = [
            DecodeHypothesis(0, 100, "acknowledge alert", 0.6 + 0.06 * i),
            DecodeHypothesis(100, 200, "status report", 0.55 + 0.06 * i),
        ]
        expected: list[CommandKind | None] = [
            CommandKind.ACKNOWLEDGE, CommandKind.QUERY,
        ]
        rounds.append(
            CalibrationRound(
                index=i, hypotheses=tuple(hyps), expected=tuple(expected)
            )
        )
    return tuple(rounds)


class TestEndToEnd(unittest.TestCase):
    def test_full_product_loop(self):
        # 1. enterprise license verified offline
        token = issue_license(
            licensee="acme", tier=Tier.ENTERPRISE,
            issued_at="2026-12-01T00:00:00Z",
            expires_at="2027-12-01T00:00:00Z", secret=SECRET,
        )
        lic = verify_license(token, SECRET, now=T0)
        require_feature(lic, Feature.MULTILINGUAL_DECODERS)
        require_feature(lic, Feature.CALIBRATED_PROFILES)

        # 2. baseline lexicon + verified language pack install
        engine = Engine()
        lex = engine.register_lexicon(
            baseline_lexicon(), at=T0, actor="ops"
        )
        install_pack(engine, spanish_pack(), lic, at=T0, actor="ops")
        self.assertEqual(len(engine.lexicons), 2)

        # 3. device enrolled; capture session opened and closed
        device = engine.enroll_device(
            Device(
                id="d-1", tenant_id="t-1", serial="SV-ACME-001",
                hardware_rev="1.0", firmware_version="1.0",
                site_label="line-3", enrolled_at=T0,
            ),
            at=T0, actor="ops",
        )
        sess = engine.open_session(
            tenant_id="t-1", device_id=device.id, wearer_id="w-1",
            environment=Environment.FACTORY,
            channels=factory_channels(),
            started_at="2026-12-26T09:05:00Z", actor="ops",
        )
        hyps = (
            DecodeHypothesis(0, 1400, "acknowledge alert", 0.92),
            DecodeHypothesis(1400, 2800, "status report", 0.88),
            DecodeHypothesis(2800, 4200, "emergency evacuate floor", 0.81),
        )
        engine.close_session(
            sess.id,
            signal_refs=(
                SignalRef(
                    window=SignalWindow(0, 4200),
                    signal_hash="b" * 64,
                    channel_count=len(factory_channels()),
                ),
            ),
            ended_at="2026-12-26T09:10:00Z", actor="ops",
        )

        # 4. deterministic decode lands with honest metrics
        report = engine.decode(
            sess.id,
            decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version="baseline-en-0.1.0",
            lexicon_id=lex.id,
            hypotheses=hyps,
            created_at="2026-12-26T09:12:00Z", actor="ops",
            result_tag=ResultTag.PILOT,
        )
        commands = {
            u.id: u.command for u in engine.utterances.values()
        }
        self.assertEqual(
            sorted(commands.values(), key=lambda c: c.value),
            [CommandKind.ACKNOWLEDGE, CommandKind.EMERGENCY, CommandKind.QUERY],
        )
        metrics = {m.name: m.value for m in report.metrics}
        self.assertEqual(metrics["utterance_count"], 3.0)
        self.assertEqual(metrics["command_coverage"], 1.0)

        # 5. portable tenant export round-trips with checksums intact
        tenant = Tenant(id="t-1", slug="acme", display_name="Acme", created_at=T0)
        wearer = Wearer(
            id="w-1", tenant_id="t-1", external_ref="mrn:1",
            display_name="J Doe",
        )
        bundle = export_tenant(
            "t-1",
            [tenant, device, wearer]
            + list(engine.sessions.values())
            + list(engine.utterances.values())
            + [report],
            "2026-12-26T09:15:00Z",
        )
        restored = ExportBundle.from_bytes(bundle.to_bytes())
        self.assertEqual(restored.records, bundle.records)
        # The platform lexicons never leak into a tenant export.
        types = {type(r).__name__ for r in restored.records}
        self.assertNotIn("CommandLexicon", types)

        # 6. audit chain is intact and covers every transition
        self.assertTrue(engine.audit.verify())
        actions = [e.action for e in engine.audit]
        self.assertEqual(
            actions,
            [
                "lexicon.registered",
                "lexicon.registered",
                "ee.lexicon.installed",
                "device.enrolled",
                "session.opened",
                "session.closed",
                "session.decoded",
            ],
        )

        # 7. 5-round per-user calibration measures gain & drift
        cal = calibrate(
            "w-1", calibration_rounds(), lic,
            result_tag=ResultTag.LABORATORY,
        )
        self.assertEqual(len(cal.rounds), 5)
        self.assertEqual(cal.rounds[-1].accuracy, 1.0)
        self.assertGreater(cal.confidence_drift, 0.0)

        # 8. pilot-tagged data can't train without consent
        with self.assertRaises(DataReuseError):
            assert_training_permitted(report)
        assert_training_permitted(
            report,
            TrainingConsent(tenant_id="t-1", granted=True,
                            scope="decoder-eval", recorded_at=T0),
        )


if __name__ == "__main__":
    unittest.main()
