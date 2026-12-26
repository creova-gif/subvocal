"""Executable THREAT_MODEL controls (Day 4).

These tests exist so the controls in docs/THREAT_MODEL.md can't rot:
the ``/ee`` boundary, no hardcoded secrets, raw-biosignal hygiene, and
tenant isolation in sessions and exports.
"""
import re
import unittest
from pathlib import Path

from benchmarks.corpus import factory_channels
from src.engine import Engine, EngineError
from src.export import ExportBundle, export_tenant
from src.schemas import (
    Device,
    Environment,
    SchemaError,
    SignalRef,
    SignalWindow,
    Tenant,
    Wearer,
)

ROOT = Path(__file__).resolve().parent.parent
T = "2026-12-26T10:00:00Z"

# Codes that would exfiltrate secrets or smuggle credentials into files.
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*=\s*[\"'][^\"']{8,}"),
    re.compile(r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def _python_files(*dirs: str) -> list[Path]:
    return sorted(
        p for d in dirs for p in (ROOT / d).rglob("*.py") if p.is_file()
    )


def _device(slug: str) -> Device:
    return Device(
        id=f"d-{slug}",
        tenant_id=f"t-{slug}",
        serial=f"SV-{slug.upper()}-001",
        hardware_rev="1.0",
        firmware_version="1.0",
        site_label=f"site-{slug}",
        enrolled_at=T,
    )


def _seed_engine(engine: Engine) -> dict[str, tuple[Device, str]]:
    """Two tenants, one enrolled device + closed session each."""
    out = {}
    for slug in ("acme", "globex"):
        device = _device(slug)
        engine.enroll_device(device, at=T, actor="ops")
        sess = engine.open_session(
            tenant_id=device.tenant_id,
            device_id=device.id,
            wearer_id=f"w-{slug}",
            environment=Environment.FACTORY,
            channels=factory_channels(),
            started_at=T,
            actor="ops",
        )
        engine.close_session(
            sess.id,
            signal_refs=(
                SignalRef(
                    window=SignalWindow(0, 500),
                    signal_hash="a" * 64,
                    channel_count=len(factory_channels()),
                ),
            ),
            ended_at=T,
            actor="ops",
        )
        out[slug] = (device, sess.id)
    return out


def _records(engine: Engine, slug: str):
    device, session_id = _seeded(engine, slug)
    return (
        Tenant(id=f"t-{slug}", slug=slug, display_name=slug, created_at=T),
        device,
        Wearer(
            id=f"w-{slug}", tenant_id=device.tenant_id,
            external_ref=f"ref:{slug}", display_name=slug,
        ),
        engine.sessions[session_id],
    )


def _seeded(engine: Engine, slug: str) -> tuple[Device, str]:
    device = engine.devices[f"d-{slug}"]
    session_id = next(
        s.id for s in engine.sessions.values() if s.device_id == device.id
    )
    return device, session_id


class TestEeBoundary(unittest.TestCase):
    def test_src_never_imports_ee(self):
        offenders = []
        for path in _python_files("src", "benchmarks", "evals"):
            text = path.read_text()
            if re.search(r"^\s*(import|from)\s+ee\b", text, re.MULTILINE):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_src_never_references_ee_paths(self):
        offenders = []
        for path in _python_files("src"):
            if '"ee/' in path.read_text() or "'ee/" in path.read_text():
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])


class TestNoHardcodedSecrets(unittest.TestCase):
    def test_no_secret_literals_or_private_keys(self):
        offenders = []
        for path in _python_files("src", "benchmarks", "evals", "ee", "tests"):
            text = path.read_text()
            for pattern in SECRET_PATTERNS:
                for m in pattern.finditer(text):
                    line = text[: m.start()].count("\n") + 1
                    offenders.append(f"{path.relative_to(ROOT)}:{line}")
        self.assertEqual(offenders, [])

    def test_test_secret_is_documented_and_not_a_deployment_key(self):
        text = (ROOT / "tests" / "test_ee.py").read_text()
        self.assertIn('"unit", "test", "vendor", "secret"', text)


class TestBiosignalHygiene(unittest.TestCase):
    def test_no_raw_biosignal_persists(self):
        """SignalRef carries a hash + channel count, never sample data."""
        engine = Engine()
        _seed_engine(engine)
        for refs in engine.signal_refs.values():
            for ref in refs:
                self.assertFalse(hasattr(ref, "samples"))
                self.assertFalse(hasattr(ref, "data"))
                self.assertEqual(len(ref.signal_hash), 64)

    def test_raw_signal_ref_requires_hash(self):
        with self.assertRaises(SchemaError):
            SignalRef(
                window=SignalWindow(0, 500),
                signal_hash="",
                channel_count=1,
            )


class TestTenantIsolation(unittest.TestCase):
    def test_export_contains_one_tenant_only(self):
        engine = Engine()
        _seed_engine(engine)
        bundle = export_tenant("t-acme", _records(engine, "acme"), T)
        blob = bundle.to_bytes()
        self.assertNotIn(b"globex", blob)
        parsed = ExportBundle.from_bytes(blob)
        self.assertEqual(parsed.tenant_id, "t-acme")

    def test_foreign_record_rejected(self):
        engine = Engine()
        _seed_engine(engine)
        foreign = Wearer(
            id="w-x", tenant_id="t-nobody",
            external_ref="ref:x", display_name="x",
        )
        with self.assertRaises(SchemaError):
            export_tenant(
                "t-acme", (*_records(engine, "acme"), foreign), T
            )

    def test_cross_tenant_session_rejected(self):
        engine = Engine()
        _seed_engine(engine)
        device_acme = engine.devices["d-acme"]
        with self.assertRaises(EngineError):
            engine.open_session(
                tenant_id="t-globex",
                device_id=device_acme.id,
                wearer_id="w-globex",
                environment=Environment.FACTORY,
                channels=factory_channels(),
                started_at="2026-12-26T11:00:00Z",
                actor="ops",
            )

    def test_tampered_export_detected(self):
        engine = Engine()
        _seed_engine(engine)
        bundle = export_tenant("t-acme", _records(engine, "acme"), T)
        tampered = bundle.to_bytes().replace(b'"acme"', b'"acmeX"', 1)
        with self.assertRaises(SchemaError):
            ExportBundle.from_bytes(tampered)


if __name__ == "__main__":
    unittest.main()
