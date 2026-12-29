"""Per-user calibration & drift measurement — the ``/ee`` 5-round tier.

The research anchor (PROJECT_SPEC.md §2) reports accuracy gains after
five fine-tuning rounds on ultra-low-power hardware. This module
measures that claim deterministically: it replays five labeled decode
rounds through the baseline classifier, computes per-round command
accuracy and mean confidence, and reports accuracy gain plus confidence
drift between the first and last rounds.

Deterministic, evidence-preserving, and gated on
``Feature.CALIBRATED_PROFILES``. Inputs carry a ``result_tag`` so pilot
and production calibrations never masquerade as synthetic.
"""
import math
from dataclasses import dataclass

from ee.license import Feature, License, require_feature
from src.engine import DecodeHypothesis, classify_command
from src.schemas import CommandKind, ResultTag, SchemaError

REQUIRED_ROUNDS = 5


@dataclass(frozen=True)
class CalibrationRound:
    """One labeled decode round: hypotheses + expected CommandKind labels."""

    index: int
    hypotheses: tuple[DecodeHypothesis, ...]
    expected: tuple[CommandKind | None, ...]

    def __post_init__(self) -> None:
        if self.index < 1:
            raise SchemaError("round index must be >= 1")
        if len(self.hypotheses) != len(self.expected):
            raise SchemaError(
                f"round {self.index}: {len(self.hypotheses)} hypotheses vs "
                f"{len(self.expected)} labels"
            )


@dataclass(frozen=True)
class RoundMetric:
    index: int
    n: int
    accuracy: float
    mean_confidence: float


@dataclass(frozen=True)
class CalibrationReport:
    """Measured outcome of a 5-round per-user calibration."""

    wearer_id: str
    result_tag: ResultTag
    rounds: tuple[RoundMetric, ...]
    accuracy_gain: float
    confidence_drift: float

    def __post_init__(self) -> None:
        if not self.wearer_id:
            raise SchemaError("calibration report requires wearer_id")
        if not isinstance(self.result_tag, ResultTag):
            raise SchemaError("calibration report requires a ResultTag")


def _mean(values: list[float]) -> float:
    return math.fsum(values) / len(values) if values else 0.0


def calibrate(
    wearer_id: str,
    rounds: tuple[CalibrationRound, ...],
    license: License | None,
    *,
    result_tag: ResultTag,
) -> CalibrationReport:
    """Score five labeled rounds against the baseline classifier.

    ``accuracy`` is the share of hypotheses whose classified
    ``CommandKind`` matches the expected label (``None`` = unclassified
    free speech). ``accuracy_gain`` and ``confidence_drift`` compare the
    last round against the first — positive gain is the few-shot effect
    the research reports.
    """
    require_feature(license, Feature.CALIBRATED_PROFILES)
    if not wearer_id:
        raise SchemaError("calibrate requires wearer_id")
    if len(rounds) != REQUIRED_ROUNDS:
        raise SchemaError(
            f"per-user calibration requires exactly {REQUIRED_ROUNDS} "
            f"rounds, got {len(rounds)}"
        )
    indices = sorted(r.index for r in rounds)
    if indices != list(range(1, REQUIRED_ROUNDS + 1)):
        raise SchemaError(
            f"round indices must be 1..{REQUIRED_ROUNDS}, got {indices}"
        )

    metrics: list[RoundMetric] = []
    for r in sorted(rounds, key=lambda r: r.index):
        hits = sum(
            classify_command(h.transcript) == e
            for h, e in zip(r.hypotheses, r.expected)
        )
        n = len(r.hypotheses)
        metrics.append(
            RoundMetric(
                index=r.index,
                n=n,
                accuracy=round(hits / n, 6) if n else 0.0,
                mean_confidence=round(
                    _mean([h.confidence for h in r.hypotheses]), 6
                ),
            )
        )

    first, last = metrics[0], metrics[-1]
    return CalibrationReport(
        wearer_id=wearer_id,
        result_tag=result_tag,
        rounds=tuple(metrics),
        accuracy_gain=round(last.accuracy - first.accuracy, 6),
        confidence_drift=round(last.mean_confidence - first.mean_confidence, 6),
    )
