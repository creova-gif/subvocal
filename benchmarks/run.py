"""Deterministic benchmark runner for subvocal (Day 3).

Runs the full engine lifecycle over the synthetic corpus and emits a
canonical JSON report. Re-running must produce identical bytes — the
committed ``report.json`` is the regression oracle. All results are
tagged ``synthetic``: this corpus is fabricated, never real biosignal
or wearer data.

Usage: ``python -m benchmarks.run`` regenerates ``benchmarks/report.json``.
"""
import json
import math
from pathlib import Path
from typing import Any

from benchmarks.corpus import CASES, PROFILES, baseline_lexicon, devices, signal_refs_for
from src.engine import Engine
from src.schemas import SCHEMA_VERSION, DecoderProfile, ResultTag

REPORT_PATH = Path(__file__).with_name("report.json")
REPORT_FORMAT = "subvocal-benchmark-report/1"
MODEL_VERSION = "baseline-en-0.1.0"

# Fixed clock: determinism comes from injected timestamps, matching the
# engine's no-clock contract.
ENROLLED_AT = "2026-12-26T08:00:00Z"
CLOSED_AT = "2026-12-26T08:10:00Z"
DECODED_AT = "2026-12-26T08:12:00Z"


def run_benchmark() -> dict[str, Any]:
    """Execute every bench case and return the report document."""
    engine = Engine()
    fleet = devices()
    for d in fleet:
        engine.enroll_device(d, at=ENROLLED_AT, actor="benchmark")
    lexicon = baseline_lexicon()
    engine.register_lexicon(lexicon, at=ENROLLED_AT, actor="benchmark")

    case_docs: list[dict[str, Any]] = []
    for i, case in enumerate(CASES):
        spec = case.session
        device = fleet[spec.device_index]
        session = engine.open_session(
            tenant_id="bench-tenant",
            device_id=device.id,
            wearer_id=spec.wearer_id,
            environment=spec.environment,
            channels=spec.channels,
            started_at=f"2026-12-26T08:0{i}:00Z",
            actor="benchmark",
        )
        hypotheses = PROFILES[case.profile]()
        engine.close_session(
            session.id,
            signal_refs=signal_refs_for(hypotheses, len(spec.channels)),
            ended_at=CLOSED_AT,
            actor="benchmark",
        )
        report = engine.decode(
            session.id,
            decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
            model_version=MODEL_VERSION,
            lexicon_id=lexicon.id,
            hypotheses=hypotheses,
            created_at=DECODED_AT,
            actor="benchmark",
            result_tag=ResultTag.SYNTHETIC,
        )
        case_docs.append(
            {
                "case": case.name,
                "profile": case.profile,
                "session_id": session.id,
                "device_id": device.id,
                "environment": spec.environment.value,
                "report_id": report.id,
                "result_tag": report.result_tag.value,
                "metrics": {
                    m.name: {"value": m.value, "evidence": list(m.evidence)}
                    for m in report.metrics
                },
            }
        )

    names = [m.name for m in report.metrics]
    aggregates = {
        n: round(
            math.fsum(c["metrics"][n]["value"] for c in case_docs)
            / len(case_docs),
            6,
        )
        for n in names
    }
    head = engine.audit.head
    return {
        "format": REPORT_FORMAT,
        "schema_version": SCHEMA_VERSION,
        "model_version": MODEL_VERSION,
        "decoder_profile": DecoderProfile.BASELINE_EN_COMMANDS.value,
        "result_tag": ResultTag.SYNTHETIC.value,
        "fleet": [
            {"device_id": d.id, "serial": d.serial, "site_label": d.site_label}
            for d in fleet
        ],
        "lexicon": {
            "lexicon_id": lexicon.id,
            "library_key": lexicon.library_key,
            "version": lexicon.version,
            "command_count": len(lexicon.commands),
        },
        "cases": case_docs,
        "aggregate_mean_metrics": aggregates,
        "audit_events": len(engine.audit),
        "audit_head_digest": head.digest if head else None,
        "audit_verified": engine.audit.verify(),
    }


def canonical_report() -> bytes:
    return json.dumps(
        run_benchmark(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def main() -> None:
    REPORT_PATH.write_bytes(canonical_report() + b"\n")
    print(f"wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
