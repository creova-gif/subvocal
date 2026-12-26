"""Reproducibility contracts for the synthetic benchmark (Day 3)."""
import unittest

from benchmarks.corpus import CASES, PROFILES, SESSIONS, baseline_lexicon, devices
from benchmarks.run import REPORT_PATH, canonical_report, run_benchmark


class TestBenchmarkReproducibility(unittest.TestCase):
    def test_report_is_byte_for_byte_deterministic(self):
        self.assertEqual(canonical_report(), canonical_report())

    def test_committed_report_matches_fresh_run(self):
        committed = REPORT_PATH.read_bytes().rstrip(b"\n")
        self.assertEqual(
            committed,
            canonical_report(),
            "benchmarks/report.json is stale — run `python -m benchmarks.run`",
        )

    def test_every_result_tagged_synthetic(self):
        report = run_benchmark()
        self.assertEqual(report["result_tag"], "synthetic")
        for case in report["cases"]:
            self.assertEqual(case["result_tag"], "synthetic")
        self.assertEqual(baseline_lexicon().result_tag.value, "synthetic")

    def test_audit_chain_inside_benchmark_verifies(self):
        report = run_benchmark()
        self.assertTrue(report["audit_verified"])
        # enroll per device + lexicon + open/close/decode per case
        self.assertEqual(
            report["audit_events"],
            len(devices()) + 1 + 3 * len(CASES),
        )

    def test_corpus_contracts(self):
        for spec in SESSIONS:
            self.assertGreaterEqual(len(spec.channels), 1)
            self.assertLess(spec.device_index, len(devices()))
        for case in CASES:
            self.assertIn(case.profile, PROFILES)
            for h in PROFILES[case.profile]():
                self.assertGreater(h.window_end_ms, h.window_start_ms)
                self.assertGreater(h.confidence, 0.0)
                self.assertLessEqual(h.confidence, 1.0)
                self.assertTrue(h.transcript.strip())

    def test_reports_cover_all_metrics(self):
        report = run_benchmark()
        expected = {
            "utterance_count", "mean_confidence",
            "command_coverage", "lexicon_coverage",
        }
        for case in report["cases"]:
            self.assertEqual(set(case["metrics"]), expected)
        self.assertEqual(set(report["aggregate_mean_metrics"]), expected)

    def test_lexicon_is_baseline_oss_profile(self):
        lx = baseline_lexicon()
        self.assertEqual(lx.decoder_profile.value, "baseline_en_commands")
        self.assertEqual(lx.language, "en")


if __name__ == "__main__":
    unittest.main()
