"""Wire contract between the TS console and the Python engine (M3->M4).

web/lib/schema.ts is the TS half; src/schemas.py is the Python half.
This test pins both sides: the emitted fixture must parse through
``from_dict``, interface field names must match dataclass fields, TS
string unions must match enum values, and the public proof doc's shape
must match what ``srv.share.proof_of_decode_doc`` actually emits.
"""
import json
import re
import unittest
from pathlib import Path

from src.engine import DecodeHypothesis
from src.schemas import (
    CaptureSession,
    ChannelSpec,
    CommandLexicon,
    DecodeReport,
    DecoderMetric,
    DecoderProfile,
    Device,
    ResultTag,
    SignalRef,
    SignalWindow,
    Tenant,
    Utterance,
    Wearer,
    field_names,
    from_dict,
)
from srv.share import proof_of_decode_doc

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB = REPO_ROOT / "web"
SCHEMA_TS = WEB / "lib" / "schema.ts"
SESSION_FIXTURE = WEB / "test" / "fixture.session.json"
DECODE_FIXTURE = WEB / "public" / "decode.fixture.json"


def ts_interface_fields(name: str) -> set[str]:
    text = SCHEMA_TS.read_text()
    m = re.search(
        rf"interface {name} \{{(.*?)\}}", text, re.DOTALL | re.MULTILINE
    )
    assert m, f"interface {name} not found in schema.ts"
    return set(re.findall(r"(\w+)\??:", m.group(1)))


class TestWireContract(unittest.TestCase):
    def test_emitted_session_parses_and_validates(self):
        data = json.loads(SESSION_FIXTURE.read_text())
        sess = from_dict(data)
        self.assertIsInstance(sess, CaptureSession)
        self.assertEqual(sess.tenant_id, "demo-tenant")
        self.assertTrue(
            all(isinstance(c, ChannelSpec) for c in sess.channels)
        )
        self.assertEqual(len(sess.channels), 4)

    def test_decode_fixture_matches_hypothesis_shape(self):
        doc = json.loads(DECODE_FIXTURE.read_text())
        expected = set(field_names(DecodeHypothesis))
        self.assertTrue(doc["hypotheses"])
        for h in doc["hypotheses"]:
            with self.subTest(hypothesis=h["transcript"]):
                self.assertEqual(set(h), expected)

    def test_interface_fields_match_dataclass_fields(self):
        pairs = {
            "SignalWindow": SignalWindow,
            "ChannelSpec": ChannelSpec,
            "Tenant": Tenant,
            "Device": Device,
            "Wearer": Wearer,
            "SignalRef": SignalRef,
            "CaptureSession": CaptureSession,
            "Utterance": Utterance,
            "DecoderMetric": DecoderMetric,
            "DecodeReport": DecodeReport,
            "CommandLexicon": CommandLexicon,
        }
        for iface, pytype in pairs.items():
            with self.subTest(interface=iface):
                # TS interfaces carry the "type" wire tag that Python
                # derives from the class name instead of storing.
                ts_fields = ts_interface_fields(iface) - {"type"}
                self.assertEqual(ts_fields, set(field_names(pytype)))

    def test_ts_string_enums_match_python_values(self):
        import src.schemas as s

        text = SCHEMA_TS.read_text()
        for ts_name, enum_cls in (
            ("ResultTag", s.ResultTag),
            ("Environment", s.Environment),
            ("ElectrodeSite", s.ElectrodeSite),
            ("SessionStatus", s.SessionStatus),
            ("DecoderProfile", s.DecoderProfile),
            ("CommandKind", s.CommandKind),
        ):
            with self.subTest(type=ts_name):
                m = re.search(
                    rf"type {ts_name} =\s*(.*?);", text, re.DOTALL
                )
                self.assertIsNotNone(m, f"{ts_name} not in schema.ts")
                ts_values = set(re.findall(r'"(\w+)"', m.group(1)))
                self.assertEqual(ts_values, {e.value for e in enum_cls})

    def test_proof_doc_shape_matches_ts_interface(self):
        report = DecodeReport(
            id="r1",
            tenant_id="t1",
            session_id="s1",
            decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version="m0",
            metrics=(DecoderMetric(name="word_accuracy", value=0.9),),
            result_tag=ResultTag.SYNTHETIC,
            created_at="2026-03-10T09:16:00Z",
        )
        doc = proof_of_decode_doc(report, attestation=None)
        ts_fields = ts_interface_fields("ProofOfDecode")
        self.assertEqual(set(doc), ts_fields)


if __name__ == "__main__":
    unittest.main()
