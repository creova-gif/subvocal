"""Live-Postgres integration test for the service layer (M2->M3).

Gated on ``SUBVOCAL_TEST_DSN`` — runs in CI against a postgres:16
service container and locally against a Docker postgres:

    export SUBVOCAL_TEST_DSN=postgresql://subvocal:subvocal@localhost:5433/subvocal

Unlike tests/test_pgstore.py (SQL shape via a fake conn), this runs the
real driver end-to-end: applies schema+seed DDL, drives the API over
HTTP, then re-reads persisted rows — including a full re-verification
of the hash-chained audit trail as stored.
"""
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")  # driver gate

from benchmarks.corpus import baseline_lexicon, factory_channels
from ee.license import Tier, issue_license
from src.audit import AuditEvent, AuditLog
from src.schemas import to_dict
from srv.api import create_server
from srv.pgstore import PostgresStore

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = (REPO_ROOT / "db" / "schema.sql").read_text()
SEED_SQL = (REPO_ROOT / "db" / "seed_demo.sql").read_text()

SECRET = "-".join(("pg", "it", "secret"))  # noqa: FLY002

DSN = os.environ.get("SUBVOCAL_TEST_DSN")
pytestmark = pytest.mark.skipif(
    not DSN, reason="SUBVOCAL_TEST_DSN not set — no live Postgres"
)

T = "2026-12-26T10:00:00Z"


def _req(base: str, method: str, path: str, body=None,
         headers: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-Actor": "integration-actor",
            **(headers or {}),
        },
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _license_token() -> str:
    return issue_license(
        licensee="it", tier=Tier.ENTERPRISE,
        issued_at="2026-12-01T00:00:00Z",
        expires_at="2027-12-01T00:00:00Z",
        secret=SECRET,
    )


def _count(conn, table: str) -> int:
    with conn.cursor() as cur:
        return cur.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


class TestLivePostgres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = psycopg.connect(DSN, autocommit=True)
        cls._reset()

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def setUp(self):
        self._reset()

    @classmethod
    def _reset(cls):
        store = PostgresStore(cls.conn)
        store.apply_schema(SCHEMA_SQL)
        store.apply_schema(SEED_SQL)
        with cls.conn.cursor() as cur:
            for t in (
                "decoder_metrics", "decode_reports", "utterances",
                "signal_refs", "channel_specs", "calibration_rounds",
                "capture_sessions",
                "command_lexicons", "devices", "audit_events",
            ):
                cur.execute(f"DELETE FROM {t}")

    def _drive_api(self, base: str) -> str:
        """Full lifecycle over HTTP; returns the report id."""
        device = {
            "type": "Device", "id": "d-pg-1", "tenant_id": "demo-tenant",
            "serial": "SV-PG-001", "hardware_rev": "1.0",
            "firmware_version": "1.0", "site_label": "pg-line",
            "enrolled_at": T,
        }
        s, r = _req(base, "POST", "/v1/devices",
                    {"record": device, "at": T})
        assert s == 201, r
        s, lx = _req(base, "POST", "/v1/lexicons",
                     {"record": to_dict(baseline_lexicon()), "at": T})
        assert s == 201, lx
        s, sess = _req(base, "POST", "/v1/sessions", {
            "tenant_id": "demo-tenant", "device_id": "d-pg-1",
            "wearer_id": "demo-wearer", "environment": "factory",
            "channels": [
                {"site": c.site.value, "gain": c.gain,
                 "sample_rate_hz": c.sample_rate_hz}
                for c in factory_channels()
            ],
            "started_at": "2026-12-26T10:05:00Z",
        })
        assert s == 201, sess
        sid = sess["id"]
        s, closed = _req(base, "POST", f"/v1/sessions/{sid}/close", {
            "signal_refs": [{
                "window": {"start_ms": 0, "end_ms": 4200},
                "signal_hash": "ab" * 32,
                "channel_count": len(factory_channels()),
            }],
            "ended_at": "2026-12-26T10:10:00Z",
        })
        assert s == 200, closed
        s, rep = _req(base, "POST", f"/v1/sessions/{sid}/decode", {
            "decoder_profile": "baseline_en_commands",
            "model_version": "baseline-en-0.1.0",
            "lexicon_id": baseline_lexicon().id,
            "hypotheses": [
                {"window_start_ms": 0, "window_end_ms": 1400,
                 "transcript": "acknowledge alert", "confidence": 0.9},
                {"window_start_ms": 1400, "window_end_ms": 2800,
                 "transcript": "status report", "confidence": 0.85},
            ],
            "created_at": "2026-12-26T10:12:00Z",
            "result_tag": "pilot",
        })
        assert s == 201, rep
        # one labeled calibration round on the decoded session — proves
        # the jsonb round-trip through PostgresStore
        s, cal = _req(base, "POST", "/v1/calibration/rounds", {
            "session_id": sid,
            "ordinal": 1,
            "hypotheses": [{
                "window_start_ms": 0, "window_end_ms": 1000,
                "transcript": "acknowledge alert", "confidence": 0.9,
            }],
            "expected": ["acknowledge"],
            "recorded_at": "2026-12-26T10:15:00Z",
            "license": _license_token(),
        })
        assert s == 201, cal
        return str(rep["id"])

    def test_full_lifecycle_persists_everything(self):
        store = PostgresStore(self.conn)
        httpd = create_server(store, port=0, secret=SECRET)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            self._drive_api(base)
        finally:
            httpd.shutdown()
            thread.join(timeout=2)

        # every row landed in Postgres
        self.assertEqual(_count(self.conn, "devices"), 1)
        self.assertEqual(_count(self.conn, "command_lexicons"), 1)
        self.assertEqual(_count(self.conn, "capture_sessions"), 1)
        self.assertEqual(
            _count(self.conn, "channel_specs"), len(factory_channels())
        )
        self.assertEqual(_count(self.conn, "signal_refs"), 1)
        self.assertEqual(_count(self.conn, "utterances"), 2)
        self.assertEqual(_count(self.conn, "decode_reports"), 1)
        self.assertEqual(_count(self.conn, "decoder_metrics"), 4)
        self.assertEqual(_count(self.conn, "calibration_rounds"), 1)
        self.assertEqual(_count(self.conn, "audit_events"), 6)

        # the jsonb round reconstructs to a usable CalibrationRound
        rounds = store.list_calibration_rounds("demo-wearer")
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0].index, 1)
        self.assertEqual(
            rounds[0].hypotheses[0].transcript, "acknowledge alert"
        )

        # the stored audit chain re-verifies end-to-end
        with self.conn.cursor() as cur:
            rows = cur.execute(
                "SELECT seq, at, actor, action, entity_type, entity_id,"
                " tenant_id, payload, prev_digest, digest"
                " FROM audit_events ORDER BY seq"
            ).fetchall()
        log = AuditLog(tuple(
            AuditEvent(
                seq=r[0], at=r[1], actor=r[2], action=r[3],
                entity_type=r[4], entity_id=r[5], tenant_id=r[6],
                payload=tuple(sorted(r[7].items())),
                prev_digest=r[8], digest=r[9],
            )
            for r in rows
        ))
        self.assertTrue(log.verify())
        self.assertEqual(
            [e.action for e in log],
            [
                "device.enrolled", "lexicon.registered",
                "session.opened", "session.closed", "session.decoded",
                "calibration.round.recorded",
            ],
        )

    def test_restart_rehydrates_from_postgres(self):
        store = PostgresStore(self.conn)
        httpd = create_server(store, port=0, secret=SECRET)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            report_id = self._drive_api(base)
        finally:
            httpd.shutdown()
            thread.join(timeout=2)

        # a second server on the same DB sees the decoded session
        store2 = PostgresStore(self.conn)
        httpd2 = create_server(store2, port=0)
        thread2 = threading.Thread(target=httpd2.serve_forever, daemon=True)
        thread2.start()
        base2 = f"http://127.0.0.1:{httpd2.server_address[1]}"
        try:
            s, rep = _req(base2, "GET", f"/v1/reports/{report_id}")
            self.assertEqual(s, 200, rep)
            self.assertEqual(rep["model_version"], "baseline-en-0.1.0")
            s, sessions = _req(base2, "GET", "/v1/sessions")
            self.assertEqual(s, 200)
            self.assertEqual(
                sessions["sessions"][0]["status"], "decoded"
            )
            s, health = _req(base2, "GET", "/healthz")
            self.assertTrue(health["ok"])
        finally:
            httpd2.shutdown()
            thread2.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
