"""Migration runner contract tests (srv/migrate.py).

Unit level runs on a fake conn — no psycopg needed; live Postgres
coverage lives behind SUBVOCAL_TEST_DSN in TestMigrationsLive.
"""
import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import srv.migrate as m

REPO_ROOT = Path(__file__).resolve().parent.parent


class FakeCursor:
    def __init__(self, conn: "FakeConn") -> None:
        self._conn = conn
        self._rows: list = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *a) -> None:
        return None

    def execute(self, sql: str, params: tuple = ()) -> None:
        self._conn.executed.append(sql)
        verb = sql.lstrip().upper().split(None, 1)[0]
        if verb == "SELECT":
            self._rows = [
                (v, s) for v, s in self._conn.ledger.items()
            ]
        elif verb == "INSERT":
            version, _name, sha, _at = params
            self._conn.ledger[version] = sha
        elif verb == "DELETE":
            self._conn.ledger.pop(str(params[0]), None)
        else:
            self._conn.ddl.append(sql)

    def fetchall(self) -> list:
        return self._rows


class FakeConn:
    """Minimal psycopg-shaped conn for the runner's call pattern."""

    def __init__(self) -> None:
        self.executed: list[str] = []
        self.ddl: list[str] = []
        self.ledger: dict[str, str] = {}
        self.txns = 0
        self._tx_error: Exception | None = None

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)

    def transaction(self) -> "_Tx":
        return _Tx(self)


class _Tx:
    def __init__(self, conn: FakeConn) -> None:
        self._conn = conn

    def __enter__(self) -> None:
        self._conn.txns += 1

    def __exit__(self, *a) -> None:
        if self._conn._tx_error is not None:
            raise self._conn._tx_error


def _write(dirpath: Path, name: str, sql: str) -> Path:
    p = dirpath / name
    p.write_text(sql)
    return p


class TestMigrationRunner(unittest.TestCase):
    def test_pending_lists_unapplied_in_order(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            _write(d, "0002_more.sql", "CREATE TABLE b (id text);")
            conn = FakeConn()
            todo = m.pending(conn, d)
            self.assertEqual(
                [(x.version, x.name) for x in todo],
                [("0001", "init"), ("0002", "more")],
            )
            # ledger was ensured
            self.assertTrue(
                any("schema_migrations" in s for s in conn.executed)
            )

    def test_apply_records_checksums_and_is_idempotent(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            sql = "CREATE TABLE a (id text);"
            _write(d, "0001_init.sql", sql)
            conn = FakeConn()
            applied = m.apply_pending(conn, d)
            self.assertEqual(len(applied), 1)
            self.assertIn(sql, conn.ddl)
            self.assertEqual(
                conn.ledger["0001"], hashlib.sha256(sql.encode()).hexdigest()
            )
            self.assertEqual(conn.txns, 1)
            # second run applies nothing
            self.assertEqual(m.apply_pending(conn, d), ())

    def test_edited_applied_migration_is_drift(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            p = _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            conn = FakeConn()
            m.apply_pending(conn, d)
            p.write_text("CREATE TABLE a (id text, extra int);")
            with self.assertRaises(m.MigrationError):
                m.pending(conn, d)

    def test_bad_filename_rejected(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "init.sql", "SELECT 1;")
            with self.assertRaises(m.MigrationError):
                m.list_migrations(d)

    def test_duplicate_versions_rejected(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_a.sql", "SELECT 1;")
            _write(d, "0001_b.sql", "SELECT 2;")
            with self.assertRaises(m.MigrationError):
                m.list_migrations(d)

    def test_status_partitions_applied_and_pending(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            _write(d, "0002_more.sql", "CREATE TABLE b (id text);")
            conn = FakeConn()
            m.apply_pending(conn, d)  # applies both
            _write(d, "0003_late.sql", "CREATE TABLE c (id text);")
            done, todo = m.status(conn, d)
            self.assertEqual([x.version for x in done], ["0001", "0002"])
            self.assertEqual([x.version for x in todo], ["0003"])


class TestMigrationRollback(unittest.TestCase):
    def test_down_files_pair_and_are_not_migrations(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            _write(d, "0001_init.down.sql", "DROP TABLE a;")
            migs = m.list_migrations(d)
            self.assertEqual(len(migs), 1)
            self.assertTrue(migs[0].down_path.name.endswith(".down.sql"))

    def test_rollback_runs_down_sql_and_clears_ledger(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            _write(d, "0001_init.down.sql", "DROP TABLE a;")
            _write(d, "0002_more.sql", "CREATE TABLE b (id text);")
            _write(d, "0002_more.down.sql", "DROP TABLE b;")
            conn = FakeConn()
            m.apply_pending(conn, d)
            self.assertEqual(set(conn.ledger), {"0001", "0002"})
            rolled = m.rollback(conn, d)
            self.assertEqual([x.version for x in rolled], ["0002"])
            self.assertIn("DROP TABLE b;", conn.ddl)
            self.assertEqual(set(conn.ledger), {"0001"})
            # the migration is pending again afterwards
            self.assertEqual(
                [x.version for x in m.pending(conn, d)], ["0002"])

    def test_apply_and_rollback_hold_advisory_lock(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            _write(d, "0001_init.down.sql", "DROP TABLE a;")
            conn = FakeConn()
            m.apply_pending(conn, d)
            self.assertTrue(
                conn.executed[0].startswith("SELECT pg_advisory_lock")
            )
            self.assertTrue(
                conn.executed[-1].startswith("SELECT pg_advisory_unlock")
            )
            conn.executed.clear()
            m.rollback(conn, d)
            self.assertTrue(
                conn.executed[0].startswith("SELECT pg_advisory_lock")
            )
            self.assertTrue(
                conn.executed[-1].startswith("SELECT pg_advisory_unlock")
            )

    def test_rollback_steps_and_empty(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            for v in ("0001", "0002"):
                _write(d, f"{v}_m{v}.sql", f"CREATE TABLE t{v} (id text);")
                _write(d, f"{v}_m{v}.down.sql", f"DROP TABLE t{v};")
            conn = FakeConn()
            m.apply_pending(conn, d)
            rolled = m.rollback(conn, d, steps=2)
            self.assertEqual([x.version for x in rolled],
                             ["0002", "0001"])
            self.assertEqual(conn.ledger, {})
            self.assertEqual(m.rollback(conn, d), ())

    def test_rollback_refuses_missing_down(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "CREATE TABLE a (id text);")
            conn = FakeConn()
            m.apply_pending(conn, d)
            with self.assertRaises(m.MigrationError):
                m.rollback(conn, d)

    def test_orphan_down_file_rejected(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            _write(d, "0001_init.sql", "SELECT 1;")
            _write(d, "0002_late.down.sql", "SELECT 0;")
            with self.assertRaises(m.MigrationError):
                m.list_migrations(d)


DSN = os.environ.get("SUBVOCAL_TEST_DSN")
SCHEMA_TABLES = {
    "tenants", "devices", "wearers", "command_lexicons",
    "capture_sessions", "channel_specs", "signal_refs", "utterances",
    "decode_reports", "decoder_metrics", "calibration_rounds",
    "audit_events", "schema_migrations", "revoked_caller_tokens",
}


@unittest.skipUnless(DSN, "SUBVOCAL_TEST_DSN not set — skipping live PG")
class TestMigrationsLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import psycopg

        cls.conn = psycopg.connect(DSN, autocommit=True)
        with cls.conn.cursor() as cur:
            for t in SCHEMA_TABLES:
                cur.execute(f"DROP TABLE IF EXISTS {t} CASCADE")

    @classmethod
    def tearDownClass(cls) -> None:
        with cls.conn.cursor() as cur:
            for t in SCHEMA_TABLES:
                cur.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        cls.conn.close()

    def test_apply_pending_creates_full_schema_once(self):
        applied = m.apply_pending(self.conn)
        self.assertEqual(
            [x.version for x in applied], ["0001", "0002", "0003"]
        )
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
            tables = {r[0] for r in cur.fetchall()}
        self.assertTrue(SCHEMA_TABLES <= tables)
        self.assertEqual(m.apply_pending(self.conn), ())


if __name__ == "__main__":
    unittest.main()
