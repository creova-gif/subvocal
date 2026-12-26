"""Contract tests for portable tenant exports (Day 1)."""
import json
import unittest

from src.export import ExportBundle, export_tenant, verify_bundle
from src.schemas import (
    CaptureSession,
    ChannelSpec,
    CommandLexicon,
    DecoderProfile,
    Device,
    ElectrodeSite,
    Environment,
    ResultTag,
    SchemaError,
    SessionStatus,
    Tenant,
    Wearer,
)

T1 = "t-1"
AT = "2026-12-26T12:00:00Z"


def tenant_records():
    return [
        Tenant(id=T1, slug="acme", display_name="Acme", created_at="2026-12-26T00:00:00Z"),
        Device(
            id="d-1", tenant_id=T1, serial="SN-0042", hardware_rev="rev-c",
            firmware_version="1.4.2", site_label="line-3",
            enrolled_at="2026-12-26T00:00:00Z",
        ),
        Wearer(id="w-1", tenant_id=T1, external_ref="mrn:8842", display_name="J Doe"),
        CaptureSession(
            id="s-1", tenant_id=T1, device_id="d-1", wearer_id="w-1",
            environment=Environment.FACTORY,
            channels=(
                ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=24.0, sample_rate_hz=1000),
            ),
            status=SessionStatus.DECODED,
            started_at="2026-12-26T09:00:00Z", ended_at="2026-12-26T09:05:00Z",
        ),
        # Platform asset: no tenant_id, must not leak into the export.
        CommandLexicon(
            id="lx-1", library_key="en/baseline-commands", version=1,
            language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            commands=("acknowledge", "status", "repeat", "help"),
            result_tag=ResultTag.SYNTHETIC,
        ),
    ]


class TestExport(unittest.TestCase):
    def test_manifest_counts_and_checksums(self):
        bundle = export_tenant(T1, tenant_records(), AT)
        m = bundle.manifest()
        self.assertEqual(m["tenant_id"], T1)
        self.assertEqual(m["format_version"], "1")
        self.assertEqual(m["record_count"], 4)
        self.assertEqual(
            m["counts_by_type"],
            {"CaptureSession": 1, "Device": 1, "Tenant": 1, "Wearer": 1},
        )
        self.assertEqual(len(m["checksums"]), 4)
        for key, digest in m["checksums"].items():
            self.assertEqual(len(digest), 64, key)

    def test_deterministic_byte_for_byte(self):
        a = export_tenant(T1, tenant_records(), AT)
        b = export_tenant(T1, list(reversed(tenant_records())), AT)
        self.assertEqual(a.to_bytes(), b.to_bytes())

    def test_platform_assets_excluded(self):
        bundle = export_tenant(T1, tenant_records(), AT)
        types = {type(r).__name__ for r in bundle.records}
        self.assertNotIn("CommandLexicon", types)

    def test_tenant_isolation_enforced(self):
        foreign = Wearer(
            id="w-2", tenant_id="t-2", external_ref="mrn:1", display_name="X"
        )
        with self.assertRaises(SchemaError):
            export_tenant(T1, tenant_records() + [foreign], AT)

    def test_round_trip_and_tamper_detection(self):
        bundle = export_tenant(T1, tenant_records(), AT)
        parsed = ExportBundle.from_bytes(bundle.to_bytes())
        self.assertEqual(parsed, bundle)
        self.assertTrue(verify_bundle(parsed))

        doc = json.loads(bundle.to_bytes().decode("utf-8"))
        doc["records"][0]["status"] = "discarded"
        with self.assertRaises(SchemaError):
            ExportBundle.from_bytes(json.dumps(doc).encode("utf-8"))

        truncated = json.dumps(
            {"manifest": doc["manifest"], "records": doc["records"][:-1]}
        ).encode("utf-8")
        with self.assertRaises(SchemaError):
            ExportBundle.from_bytes(truncated)

    def test_export_is_plain_json(self):
        doc = json.loads(export_tenant(T1, tenant_records(), "x").to_bytes())
        self.assertEqual(doc["manifest"]["tenant_id"], T1)
        self.assertEqual(doc["manifest"]["format_version"], "1")
        # Tenant records carry their identity in "id"; everything else
        # must be scoped to the exported tenant.
        self.assertTrue(
            all(r.get("tenant_id", r["id"]) == T1 for r in doc["records"])
        )


if __name__ == "__main__":
    unittest.main()
