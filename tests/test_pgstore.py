"""SQL-emission tests for srv.pgstore (M2->M3).

``psycopg`` is optional: the whole module skips when the driver is not
installed (local stdlib-only runs). When installed — e.g. the Docker
verify stage — these tests pin the SQL shape against db/schema.sql
using a recording fake connection; no live server required.
"""
import unittest
from typing import Self

import pytest

psycopg = pytest.importorskip("psycopg")  # driver gate

from benchmarks.corpus import factory_channels
from src.engine import DecodeHypothesis, Engine
from src.schemas import (
    CommandLexicon,
    DecoderProfile,
    Device,
    Environment,
    ResultTag,
    SignalRef,
    SignalWindow,
)
from srv.pgstore import PostgresStore

T = "2026-12-26T10:00:00Z"


class FakeCursor:
    def __init__(self, conn: "FakeConn") -> None:
        self.conn = conn
        self._rows: list[tuple] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args) -> None:
        return None

    def execute(self, sql: str, params=None):
        self.conn.calls.append((sql.strip(), params))
        self._rows = []
        return self

    def executemany(self, sql: str, params) -> None:
        for p in params:
            self.conn.calls.append((sql.strip(), p))

    def fetchall(self) -> list[tuple]:
        return self._rows


class FakeConn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple | None]] = []

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)


def _device() -> Device:
    return Device(
        id="d-1", tenant_id="t-1", serial="SV-ACME-001",
        hardware_rev="1.0", firmware_version="1.0",
        site_label="line-3", enrolled_at=T,
    )


def _lexicon() -> CommandLexicon:
    return CommandLexicon(
        id="lx-1", library_key="en/baseline-commands", version=1,
        language="en", decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        commands=("acknowledge alert", "status report"),
        result_tag=ResultTag.SYNTHETIC,
    )


def _engine_with_state() -> Engine:
    engine = Engine()
    engine.enroll_device(_device(), at=T, actor="ops")
    engine.register_lexicon(_lexicon(), at=T, actor="ops")
    sess = engine.open_session(
        tenant_id="t-1", device_id="d-1", wearer_id="w-1",
        environment=Environment.FACTORY,
        channels=factory_channels(),
        started_at=T, actor="ops",
    )
    engine.close_session(
        sess.id,
        signal_refs=(SignalRef(
            window=SignalWindow(0, 100),
            signal_hash="f" * 64, channel_count=1,
        ),),
        ended_at=T, actor="ops",
    )
    engine.decode(
        sess.id,
        decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        model_version="m", lexicon_id="lx-1",
        hypotheses=(DecodeHypothesis(0, 100, "acknowledge alert", 0.9),),
        created_at=T, actor="ops",
    )
    return engine


class TestPostgresStoreSql(unittest.TestCase):
    def setUp(self):
        self.conn = FakeConn()
        self.store = PostgresStore(self.conn)
        self.engine = _engine_with_state()

    def test_put_device_sql(self):
        self.store.put_device(_device())
        sql, params = self.conn.calls[-1]
        self.assertIn("INSERT INTO devices", sql)
        self.assertIn("ON CONFLICT (id) DO NOTHING", sql)
        self.assertEqual(params[0], "d-1")
        self.assertIn("SV-ACME-001", params)

    def test_put_lexicon_sql(self):
        self.store.put_lexicon(_lexicon())
        sql, _params = self.conn.calls[-1]
        self.assertIn("INSERT INTO command_lexicons", sql)
        # platform asset: no tenant column anywhere
        self.assertNotIn("tenant", sql)

    def test_put_session_writes_channels(self):
        sess = next(iter(self.engine.sessions.values()))
        self.store.put_session(sess)
        sqls = [c[0] for c in self.conn.calls]
        self.assertTrue(any("INSERT INTO capture_sessions" in s for s in sqls))
        self.assertTrue(any("INSERT INTO channel_specs" in s for s in sqls))
        # one row per channel, ordinals preserved
        chan_calls = [
            c for c in self.conn.calls
            if "INSERT INTO channel_specs" in c[0]
        ]
        self.assertEqual(len(chan_calls), len(sess.channels))

    def test_put_signal_refs_ordinals(self):
        refs = (
            SignalRef(window=SignalWindow(0, 100),
                      signal_hash="a" * 64, channel_count=2),
            SignalRef(window=SignalWindow(100, 200),
                      signal_hash="b" * 64, channel_count=2),
        )
        self.store.put_signal_refs("sess-x", refs)
        chan_calls = [
            c for c in self.conn.calls
            if "INSERT INTO signal_refs" in c[0]
        ]
        self.assertEqual([c[1][1] for c in chan_calls], [0, 1])
        # hash only — never raw samples
        for sql, params in chan_calls:
            self.assertIn("signal_hash", sql)
            self.assertNotIn("samples", sql)

    def test_put_report_writes_metrics(self):
        report = next(iter(self.engine.reports.values()))
        self.store.put_report(report)
        metric_calls = [
            c for c in self.conn.calls
            if "INSERT INTO decoder_metrics" in c[0]
        ]
        self.assertEqual(len(metric_calls), len(report.metrics))

    def test_append_audit_writes_chain_fields(self):
        events = tuple(self.engine.audit)
        self.store.append_audit(events)
        sql, params = self.conn.calls[-1]
        self.assertIn("prev_digest", sql)
        self.assertIn("digest", sql)
        self.assertEqual(params[-2], events[-1].prev_digest)
        self.assertEqual(params[-1], events[-1].digest)


if __name__ == "__main__":
    unittest.main()
