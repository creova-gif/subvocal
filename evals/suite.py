"""Held-out eval suite for subvocal (Day 3).

These cases are deliberately NOT in ``benchmarks/corpus.py``: the corpus
is for tuning, this suite is for measuring. Labels are expert-adjudicated
expectations for the ``CommandKind`` each transcript should carry
(``None`` = unclassified free speech), including labeled misses where
the baseline token classifier is expected to disagree. Data is
fabricated, so everything is tagged ``ResultTag.SYNTHETIC``.
"""
from dataclasses import dataclass

from benchmarks.corpus import _h, clinic_channels, factory_channels, field_channels
from src.engine import DecodeHypothesis
from src.schemas import (
    ChannelSpec,
    CommandKind,
    CommandLexicon,
    DecoderProfile,
    Environment,
    ResultTag,
)


def held_out_lexicon() -> CommandLexicon:
    """Eval lexicon on a separate library key — never used for tuning."""
    return CommandLexicon(
        id="lex-eval-en-1",
        library_key="eval/en-baseline-commands",
        version=1,
        language="en",
        decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        commands=(
            "acknowledge page",
            "status board",
            "go to gate 4",
            "open orders",
            "emergency",
            "dictate chart note",
        ),
        result_tag=ResultTag.SYNTHETIC,
    )


@dataclass(frozen=True)
class EvalCase:
    """One held-out decode scenario with expert command labels."""

    name: str
    environment: Environment
    channels: tuple[ChannelSpec, ...]
    hypotheses: tuple[DecodeHypothesis, ...]
    expected_commands: tuple[CommandKind | None, ...]

    def __post_init__(self) -> None:
        if len(self.hypotheses) != len(self.expected_commands):
            raise ValueError(
                f"{self.name}: {len(self.hypotheses)} hypotheses vs "
                f"{len(self.expected_commands)} labels"
            )


def cases() -> tuple[EvalCase, ...]:
    return (
        EvalCase(
            name="triage-commands",
            environment=Environment.CLINIC,
            channels=clinic_channels(),
            hypotheses=(
                _h(0, "acknowledge page", 0.91),
                _h(1, "status board", 0.86),
                _h(2, "dictate chart note", 0.80),
            ),
            expected_commands=(
                CommandKind.ACKNOWLEDGE,
                CommandKind.QUERY,
                CommandKind.DICTATE,
            ),
        ),
        EvalCase(
            name="gate-movement",
            environment=Environment.FIELD_OPS,
            channels=field_channels(),
            hypotheses=(
                _h(0, "go to gate 4", 0.84),
                _h(1, "open orders", 0.78),
                _h(2, "weather is turning", 0.55),
            ),
            expected_commands=(
                CommandKind.NAVIGATE,
                CommandKind.NAVIGATE,
                None,
            ),
        ),
        # Labeled miss: "help" is a first-token emergency in the baseline
        # table, but adjudication says this utterance is conversational —
        # the baseline is expected to disagree here.
        EvalCase(
            name="false-emergency",
            environment=Environment.FACTORY,
            channels=factory_channels(),
            hypotheses=(
                _h(0, "emergency", 0.95),
                _h(1, "help wanted sign on door", 0.60),
            ),
            expected_commands=(
                CommandKind.EMERGENCY,
                None,
            ),
        ),
        EvalCase(
            name="free-speech",
            environment=Environment.CONSUMER,
            channels=field_channels(),
            hypotheses=(
                _h(0, "call me when you land", 0.66),
                _h(1, "the sky is blue", 0.71),
            ),
            expected_commands=(None, None),
        ),
    )
