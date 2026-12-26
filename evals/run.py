"""Held-out eval runner for subvocal (Day 3).

Executes each labeled case in a fresh ``Engine`` and compares the
baseline classifier's ``CommandKind`` assignments against expert labels.
Deterministic: re-runs produce identical bytes; the committed
``evals/report.json`` is the oracle.

Usage: ``python -m evals.run`` regenerates ``evals/report.json``.
"""
import json
from pathlib import Path
from typing import Any

from benchmarks.corpus import signal_refs_for
from evals.suite import cases, held_out_lexicon
from src.engine import Engine
from src.schemas import (
    SCHEMA_VERSION,
    DecoderProfile,
    Device,
    ResultTag,
)

REPORT_PATH = Path(__file__).with_name("report.json")
REPORT_FORMAT = "subvocal-eval-report/1"
MODEL_VERSION = "baseline-en-0.1.0"
T = "2026-12-26T09:00:00Z"


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }


def run_eval() -> dict[str, Any]:
    lexicon = held_out_lexicon()
    case_docs: list[dict[str, Any]] = []
    tp = fp = fn = 0  # micro counts over CommandKind classes
    correct = total = 0

    for ci, case in enumerate(cases()):
        engine = Engine()
        engine.register_lexicon(lexicon, at=T, actor="eval")
        engine.enroll_device(
            Device(
                id=f"dev-eval-{ci}", tenant_id="eval-tenant",
                serial=f"SN-E-{ci:04d}", hardware_rev="rev-c",
                firmware_version="1.4.2", site_label="eval",
                enrolled_at=T,
            ),
            at=T, actor="eval",
        )
        session = engine.open_session(
            tenant_id="eval-tenant",
            device_id=f"dev-eval-{ci}",
            wearer_id=f"w-eval-{ci}",
            environment=case.environment,
            channels=case.channels,
            started_at=T,
            actor="eval",
        )
        engine.close_session(
            session.id,
            signal_refs=signal_refs_for(case.hypotheses, len(case.channels)),
            ended_at="2026-12-26T09:10:00Z",
            actor="eval",
        )
        report = engine.decode(
            session.id,
            decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version=MODEL_VERSION,
            lexicon_id=lexicon.id,
            hypotheses=case.hypotheses,
            created_at="2026-12-26T09:12:00Z",
            actor="eval",
            result_tag=ResultTag.SYNTHETIC,
        )
        # Utterance dict preserves insertion order == hypothesis order.
        got = tuple(
            u.command
            for u in engine.utterances.values()
            if u.session_id == session.id
        )
        per_utt = []
        for h, expected, detected in zip(case.hypotheses, case.expected_commands, got):
            match = detected == expected
            per_utt.append(
                {
                    "transcript": h.transcript,
                    "expected": expected.value if expected else None,
                    "detected": detected.value if detected else None,
                    "match": match,
                }
            )
            total += 1
            correct += int(match)
            # Micro PRF over CommandKind classes; None is the
            # "unclassified" label and contributes fp/fn, not tp.
            tp += int(detected is not None and match)
            fp += int(detected is not None and not match)
            fn += int(expected is not None and not match)
        n = len(per_utt)
        case_docs.append(
            {
                "case": case.name,
                "environment": case.environment.value,
                "report_id": report.id,
                "utterances": per_utt,
                "case_accuracy": round(
                    sum(1 for u in per_utt if u["match"]) / n, 6
                ),
                "exact_match": all(u["match"] for u in per_utt),
            }
        )

    exact = sum(1 for c in case_docs if c["exact_match"])
    return {
        "format": REPORT_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "model_version": MODEL_VERSION,
        "result_tag": ResultTag.SYNTHETIC.value,
        "suite": "held-out",
        "lexicon_key": lexicon.library_key,
        "cases": case_docs,
        "metrics": {
            "command_classification": _prf(tp, fp, fn),
            "accuracy": round(correct / total, 6),
            "exact_match_rate": round(exact / len(case_docs), 6),
            "n_cases": len(case_docs),
            "n_utterances": total,
        },
    }


def canonical_report() -> bytes:
    return json.dumps(
        run_eval(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def main() -> None:
    REPORT_PATH.write_bytes(canonical_report() + b"\n")
    print(f"wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
