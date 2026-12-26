"""Reproducibility contracts for the held-out eval suite (Day 3)."""
import unittest

from benchmarks.corpus import baseline_lexicon
from evals.run import REPORT_PATH, canonical_report, run_eval
from evals.suite import cases, held_out_lexicon


class TestEvalReproducibility(unittest.TestCase):
    def test_report_is_byte_for_byte_deterministic(self):
        self.assertEqual(canonical_report(), canonical_report())

    def test_committed_report_matches_fresh_run(self):
        committed = REPORT_PATH.read_bytes().rstrip(b"\n")
        self.assertEqual(
            committed,
            canonical_report(),
            "evals/report.json is stale — run `python -m evals.run`",
        )

    def test_every_result_tagged_synthetic(self):
        report = run_eval()
        self.assertEqual(report["result_tag"], "synthetic")
        self.assertEqual(held_out_lexicon().result_tag.value, "synthetic")

    def test_held_out_keys_are_separate(self):
        self.assertNotEqual(
            held_out_lexicon().library_key, baseline_lexicon().library_key
        )
        self.assertNotEqual(held_out_lexicon().id, baseline_lexicon().id)

    def test_labels_align_with_hypotheses(self):
        for case in cases():
            self.assertEqual(
                len(case.hypotheses), len(case.expected_commands), case.name
            )

    def test_metrics_are_honest(self):
        metrics = run_eval()["metrics"]
        prf = metrics["command_classification"]
        for key in ("precision", "recall", "f1"):
            self.assertGreaterEqual(prf[key], 0.0)
            self.assertLessEqual(prf[key], 1.0)
        # The suite includes a labeled miss: perfect scores would mean
        # the eval isn't measuring anything.
        self.assertLess(metrics["exact_match_rate"], 1.0)
        self.assertLess(metrics["accuracy"], 1.0)
        self.assertEqual(metrics["n_cases"], len(cases()))

    def test_case_docs_carry_per_utterance_labels(self):
        report = run_eval()
        for case in report["cases"]:
            for u in case["utterances"]:
                self.assertIn("expected", u)
                self.assertIn("detected", u)
                self.assertIn("match", u)


if __name__ == "__main__":
    unittest.main()
