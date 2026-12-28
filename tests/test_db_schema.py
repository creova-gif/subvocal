"""Parity contract: db/schema.sql columns vs src/schemas.py fields (M2->M3)."""
import re
import unittest
from pathlib import Path

import src.audit as audit_mod
import src.schemas as schema_mod
from src.schemas import field_names

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = REPO_ROOT / "db" / "schema.sql"

# record type -> (table, extra non-field columns, field->column renames)
TABLE_MAP: dict[str, tuple[str, set[str], dict[str, str]]] = {
    "Tenant": ("tenants", set(), {}),
    "Device": ("devices", set(), {}),
    "Wearer": ("wearers", set(), {}),
    "CommandLexicon": ("command_lexicons", set(), {}),
    "CaptureSession": ("capture_sessions", set(), {}),
    "ChannelSpec": ("channel_specs", {"session_id", "ordinal"}, {}),
    "SignalRef": ("signal_refs", {"session_id", "ordinal"}, {}),
    "Utterance": ("utterances", set(), {}),
    "DecodeReport": ("decode_reports", set(), {}),
    "DecoderMetric": ("decoder_metrics", {"report_id", "ordinal"}, {}),
    "AuditEvent": ("audit_events", set(), {}),
    "PartnerInquiry": ("partner_inquiries", set(), {}),
}

# fields serialized into child tables
SCALAR_ONLY: dict[str, set[str]] = {
    "CaptureSession": {"channels"},
    "DecodeReport": {"metrics"},
}
WINDOW_FIELDS = {"window"}  # -> start_ms / end_ms

# non-record tables outside the src/schemas parity contract
EE_TABLES = {"calibration_rounds", "revoked_caller_tokens"}


def table_columns(sql: str) -> dict[str, set[str]]:
    tables: dict[str, set[str]] = {}
    for m in re.finditer(
        r"CREATE TABLE(?: IF NOT EXISTS)? (\w+)\s*\((.*?)\);", sql, re.DOTALL
    ):
        name, body = m.group(1), m.group(2)
        cols = set()
        for line in body.splitlines():
            line = line.strip().rstrip(",")
            if not line or line.upper().startswith(
                ("PRIMARY KEY", "UNIQUE", "CHECK", "FOREIGN KEY")
            ):
                continue
            cols.add(line.split()[0])
        tables[name] = cols
    return tables


class TestSchemaParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = table_columns(SCHEMA_SQL.read_text())

    def test_every_mapped_table_exists(self):
        for table, _, _ in TABLE_MAP.values():
            with self.subTest(table=table):
                self.assertIn(table, self.tables)

    def test_columns_cover_record_fields(self):
        types = {
            n: getattr(schema_mod, n)
            for n in TABLE_MAP
            if hasattr(schema_mod, n)
        }
        types["AuditEvent"] = audit_mod.AuditEvent
        for rec_name, (table, extras, renames) in TABLE_MAP.items():
            cols = self.tables[table]
            expected_cols = set(extras)
            for fname in field_names(types[rec_name]):
                if fname in SCALAR_ONLY.get(rec_name, set()):
                    continue
                if fname in WINDOW_FIELDS:
                    expected_cols |= {"start_ms", "end_ms"}
                else:
                    expected_cols.add(renames.get(fname, fname))
            with self.subTest(table=table):
                self.assertEqual(
                    expected_cols - cols,
                    set(),
                    f"{table} missing columns: {expected_cols - cols}",
                )

    def test_no_orphan_tables(self):
        mapped = {t for t, _, _ in TABLE_MAP.values()}
        self.assertEqual(set(self.tables) - mapped - EE_TABLES, set())

    def test_calibration_rounds_columns(self):
        # ee-boundary table (not a src record): rounds keyed by wearer,
        # session bound for tenant derivation
        self.assertEqual(
            self.tables["calibration_rounds"],
            {"wearer_id", "ordinal", "session_id", "tenant_id",
             "hypotheses", "expected", "recorded_at"},
        )

    def test_audit_chain_columns_present(self):
        cols = self.tables["audit_events"]
        self.assertTrue({"seq", "prev_digest", "digest"} <= cols)

    def test_tenant_scoped_tables_have_tenant_index(self):
        sql = SCHEMA_SQL.read_text()
        for table in (
            "devices", "wearers", "capture_sessions",
            "utterances", "decode_reports", "audit_events",
            "calibration_rounds",
        ):
            with self.subTest(table=table):
                self.assertIn(f"{table}_tenant_idx", sql)

    def test_command_lexicons_have_no_tenant_column(self):
        # platform asset must not be tenant-scoped
        self.assertNotIn("tenant_id", self.tables["command_lexicons"])

    def test_signal_refs_carry_no_samples(self):
        # raw biosignal must never persist — hash only
        cols = self.tables["signal_refs"]
        self.assertIn("signal_hash", cols)
        self.assertNotIn("samples", cols)
        self.assertNotIn("data", cols)


if __name__ == "__main__":
    unittest.main()
