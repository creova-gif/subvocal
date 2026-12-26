"""Contract tests for the commercial /ee boundary (Day 4)."""
import unittest

from benchmarks.corpus import baseline_lexicon
from ee.calibration import CalibrationRound, calibrate
from ee.license import (
    Feature,
    LicenseError,
    Tier,
    issue_license,
    require_feature,
    verify_license,
)
from ee.packs import LanguagePack, install_pack
from ee.training import DataReuseError, TrainingConsent, assert_training_permitted
from src.engine import DecodeHypothesis, Engine
from src.schemas import (
    CommandKind,
    CommandLexicon,
    DecoderProfile,
    ResultTag,
    SchemaError,
    Tenant,
    Wearer,
)

SECRET = "-".join(("unit", "test", "vendor", "secret"))  # noqa: FLY002
T = "2026-12-26T10:00:00Z"


def ent_license(tier: Tier = Tier.ENTERPRISE):
    return verify_license(
        issue_license(
            licensee="acme",
            tier=tier,
            issued_at="2026-12-01T00:00:00Z",
            expires_at="2027-12-01T00:00:00Z",
            secret=SECRET,
        ),
        SECRET,
        now=T,
    )


def spanish_pack() -> LanguagePack:
    return LanguagePack(
        key="ee/es-commands-v1",
        language="es",
        verified_by="ling-review@subvocal",
        evidence="verified-against-200-labeled-es-utterances",
        lexicon=CommandLexicon(
            id="lx-es-1",
            library_key="ee/es-baseline-commands",
            version=1,
            language="es",
            decoder_profile=DecoderProfile.MULTILINGUAL_TRANSFER,
            commands=("confirmar alerta", "estado del tablero", "emergencia"),
            result_tag=ResultTag.LABORATORY,
        ),
    )


def five_rounds() -> tuple[CalibrationRound, ...]:
    """Five labeled rounds; early rounds slip on 'muffled phrase'."""
    rounds = []
    for i in range(1, 6):
        acc_hypotheses = [
            DecodeHypothesis(0, 100, "acknowledge alert", 0.7 + 0.05 * i),
            DecodeHypothesis(100, 200, "status report", 0.65 + 0.05 * i),
        ]
        expected: list[CommandKind | None] = [
            CommandKind.ACKNOWLEDGE, CommandKind.QUERY
        ]
        if i < 3:
            # A degraded utterance misclassifies early on.
            acc_hypotheses.append(
                DecodeHypothesis(200, 300, "help wanted sign", 0.5)
            )
            expected.append(None)
        rounds.append(
            CalibrationRound(
                index=i,
                hypotheses=tuple(acc_hypotheses),
                expected=tuple(expected),
            )
        )
    return tuple(rounds)


class TestLicense(unittest.TestCase):
    def test_issue_verify_round_trip(self):
        lic = ent_license()
        self.assertEqual(lic.licensee, "acme")
        self.assertEqual(lic.tier, Tier.ENTERPRISE)
        self.assertTrue(lic.has(Feature.MULTILINGUAL_DECODERS))
        self.assertTrue(lic.has(Feature.CALIBRATED_PROFILES))
        self.assertTrue(lic.has(Feature.OEM_COMPLIANCE))

    def test_tampered_and_wrong_secret_rejected(self):
        token = issue_license(
            licensee="acme", tier=Tier.ENTERPRISE,
            issued_at="x", expires_at="2999-01-01", secret=SECRET,
        )
        with self.assertRaises(LicenseError):
            verify_license(token, "other-secret", now=T)
        payload, sig = token.split(".")
        with self.assertRaises(LicenseError):
            verify_license(f"{payload[::-1]}.{sig}", SECRET, now=T)

    def test_expired_and_malformed_rejected(self):
        token = issue_license(
            licensee="acme", tier=Tier.DEVELOPER,
            issued_at="2020-01-01", expires_at="2021-01-01", secret=SECRET,
        )
        with self.assertRaises(LicenseError):
            verify_license(token, SECRET, now=T)
        with self.assertRaises(LicenseError):
            verify_license("not-a-token", SECRET, now=T)

    def test_feature_gating_by_tier(self):
        dev = ent_license(Tier.DEVELOPER)
        self.assertTrue(dev.has(Feature.MULTILINGUAL_DECODERS))
        with self.assertRaises(LicenseError):
            require_feature(dev, Feature.CALIBRATED_PROFILES)
        with self.assertRaises(LicenseError):
            require_feature(dev, Feature.OEM_COMPLIANCE)
        with self.assertRaises(LicenseError):
            require_feature(None, Feature.MULTILINGUAL_DECODERS)


class TestLanguagePacks(unittest.TestCase):
    def test_install_requires_entitlement(self):
        engine = Engine()
        with self.assertRaises(LicenseError):
            install_pack(engine, spanish_pack(), None, at=T, actor="ops")
        self.assertEqual(engine.lexicons, {})

    def test_install_registers_lexicon_and_audits(self):
        engine = Engine()
        lx = install_pack(
            engine, spanish_pack(), ent_license(), at=T, actor="ops"
        )
        self.assertIs(engine.lexicons[lx.id], lx)
        head = engine.audit.head
        self.assertEqual(head.action, "ee.lexicon.installed")
        self.assertEqual(dict(head.payload)["language"], "es")
        self.assertTrue(engine.audit.verify())

    def test_install_rejects_conflicting_lexicon_id(self):
        engine = Engine()
        engine.register_lexicon(
            baseline_lexicon(), at=T, actor="ops"
        )
        clash = LanguagePack(
            key="ee/en-shadow",
            language="en",
            verified_by="x",
            evidence="y",
            lexicon=CommandLexicon(
                id=baseline_lexicon().id,
                library_key="ee/en-shadow",
                version=1,
                language="en",
                decoder_profile=DecoderProfile.MULTILINGUAL_TRANSFER,
                commands=("different",),
            ),
        )
        with self.assertRaises(LicenseError):
            install_pack(engine, clash, ent_license(), at=T, actor="ops")

    def test_pack_language_must_match_lexicon(self):
        with self.assertRaises(SchemaError):
            LanguagePack(
                key="bad", language="fr", verified_by="x", evidence="y",
                lexicon=spanish_pack().lexicon,
            )


class TestCalibration(unittest.TestCase):
    def test_requires_entitlement(self):
        with self.assertRaises(LicenseError):
            calibrate("w-1", five_rounds(), None, result_tag=ResultTag.SYNTHETIC)

    def test_requires_exactly_five_sequential_rounds(self):
        lic = ent_license()
        with self.assertRaises(SchemaError):
            calibrate("w-1", five_rounds()[:4], lic, result_tag=ResultTag.SYNTHETIC)
        dup = five_rounds()[:4] + (five_rounds()[0],)
        with self.assertRaises(SchemaError):
            calibrate("w-1", dup, lic, result_tag=ResultTag.SYNTHETIC)

    def test_report_measures_gain_and_drift(self):
        report = calibrate(
            "w-line-7", five_rounds(), ent_license(),
            result_tag=ResultTag.LABORATORY,
        )
        self.assertEqual(len(report.rounds), 5)
        # Rounds 1-2 include the misclassified "help wanted" utterance.
        self.assertLess(report.rounds[0].accuracy, 1.0)
        self.assertEqual(report.rounds[-1].accuracy, 1.0)
        self.assertGreater(report.accuracy_gain, 0.0)
        self.assertGreater(report.confidence_drift, 0.0)
        self.assertEqual(report.result_tag, ResultTag.LABORATORY)


class TestTrainingGate(unittest.TestCase):
    def test_open_tags_pass_freely(self):
        assert_training_permitted(baseline_lexicon())  # synthetic

    def test_untagged_records_denied_by_default(self):
        wearer = Wearer(
            id="w-1", tenant_id="t-1", external_ref="mrn:1", display_name="x"
        )
        with self.assertRaises(DataReuseError):
            assert_training_permitted(wearer)

    def test_consent_must_match_tenant(self):
        wearer = Wearer(
            id="w-1", tenant_id="t-1", external_ref="mrn:1", display_name="x"
        )
        wrong = TrainingConsent(
            tenant_id="t-2", granted=True, scope="train", recorded_at=T
        )
        with self.assertRaises(DataReuseError):
            assert_training_permitted(wearer, wrong)
        right = TrainingConsent(
            tenant_id="t-1", granted=True, scope="train", recorded_at=T
        )
        assert_training_permitted(wearer, right)

    def test_denied_consent_denies(self):
        tenant = Tenant(id="t-1", slug="acme", display_name="A", created_at=T)
        refused = TrainingConsent(
            tenant_id="t-1", granted=False, scope="train", recorded_at=T
        )
        with self.assertRaises(DataReuseError):
            assert_training_permitted(tenant, refused)


if __name__ == "__main__":
    unittest.main()
