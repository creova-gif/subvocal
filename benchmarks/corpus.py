"""Synthetic benchmark corpus for subvocal (Day 3).

Every artifact here is fabricated — tagged ``ResultTag.SYNTHETIC`` per
docs/evaluation/EVALUATION_METHODOLOGY.md. Corpus items are for tuning
and regression; the held-out eval suite lives separately in ``evals/``.

Corpus layout: fixed device fleet + channel layouts per environment, a
baseline English command lexicon, and decoder-behavior profiles that
simulate edge-decoder hypotheses (varying confidence, lexicon coverage,
and free-form noise) — no real biosignal data is used or required.
"""
from collections.abc import Callable
from dataclasses import dataclass

from src.engine import DecodeHypothesis
from src.schemas import (
    ChannelSpec,
    CommandLexicon,
    DecoderProfile,
    Device,
    ElectrodeSite,
    Environment,
    ResultTag,
    SignalRef,
    SignalWindow,
)

TENANT = "bench-tenant"
AT = "2026-12-26T08:00:00Z"


def devices() -> tuple[Device, ...]:
    """Three enrolled patches: factory line, sterile clinic, field kit."""
    return (
        Device(
            id="dev-factory-1", tenant_id=TENANT, serial="SN-F-0101",
            hardware_rev="rev-c", firmware_version="1.4.2",
            site_label="line-3", enrolled_at=AT,
        ),
        Device(
            id="dev-clinic-1", tenant_id=TENANT, serial="SN-C-0207",
            hardware_rev="rev-c", firmware_version="1.4.2",
            site_label="bay-2", enrolled_at=AT,
        ),
        Device(
            id="dev-field-1", tenant_id=TENANT, serial="SN-X-0333",
            hardware_rev="rev-b", firmware_version="1.3.9",
            site_label="kit-5", enrolled_at=AT,
        ),
    )


def baseline_lexicon() -> CommandLexicon:
    """The OSS baseline English silent-command vocabulary."""
    return CommandLexicon(
        id="lex-bench-en-1",
        library_key="bench/en-baseline-commands",
        version=1,
        language="en",
        decoder_profile=DecoderProfile.BASELINE_EN_COMMANDS,
        commands=(
            "acknowledge alert",
            "confirm reading",
            "status report",
            "repeat last",
            "go to bay 7",
            "open checklist",
            "emergency",
            "dictate note",
        ),
        result_tag=ResultTag.SYNTHETIC,
    )


def factory_channels() -> tuple[ChannelSpec, ...]:
    return (
        ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=32.0, sample_rate_hz=1000),
        ChannelSpec(site=ElectrodeSite.MASSETER_R, gain=32.0, sample_rate_hz=1000),
        ChannelSpec(site=ElectrodeSite.SUPRAHYOID, gain=24.0, sample_rate_hz=1000),
    )


def clinic_channels() -> tuple[ChannelSpec, ...]:
    return (
        ChannelSpec(site=ElectrodeSite.MASSETER_L, gain=24.0, sample_rate_hz=2000),
        ChannelSpec(site=ElectrodeSite.SUPRAHYOID, gain=24.0, sample_rate_hz=2000),
        ChannelSpec(site=ElectrodeSite.PLATYSMA, gain=16.0, sample_rate_hz=2000),
    )


def field_channels() -> tuple[ChannelSpec, ...]:
    return (
        ChannelSpec(site=ElectrodeSite.MASSETER_R, gain=48.0, sample_rate_hz=1000),
        ChannelSpec(site=ElectrodeSite.SUPRAHYOID, gain=48.0, sample_rate_hz=1000),
    )


@dataclass(frozen=True)
class SessionSpec:
    """A capture-session fixture: who wore which patch where."""

    name: str
    environment: Environment
    device_index: int
    wearer_id: str
    channels: tuple[ChannelSpec, ...]


SESSIONS: tuple[SessionSpec, ...] = (
    SessionSpec("factory-shift-a", Environment.FACTORY, 0, "w-line-7", factory_channels()),
    SessionSpec("clinic-rounds", Environment.CLINIC, 1, "w-rn-2", clinic_channels()),
    SessionSpec("field-perimeter", Environment.FIELD_OPS, 2, "w-ops-4", field_channels()),
    SessionSpec("consumer-commute", Environment.CONSUMER, 2, "w-ops-4", field_channels()),
)


def _h(i: int, transcript: str, confidence: float, span_ms: int = 1400) -> DecodeHypothesis:
    start = 1000 + i * 2000
    return DecodeHypothesis(start, start + span_ms, transcript, confidence)


def clean_commands() -> tuple[DecodeHypothesis, ...]:
    """High-confidence, all-lexicon decode — the happy path."""
    return (
        _h(0, "acknowledge alert", 0.93),
        _h(1, "status report", 0.88),
        _h(2, "go to bay 7", 0.85),
    )


def noisy_plant() -> tuple[DecodeHypothesis, ...]:
    """Factory-floor decode: commands plus free-form speech, mid confidence."""
    return (
        _h(0, "acknowledge alert", 0.81),
        _h(1, "the line pressure is dropping", 0.62),
        _h(2, "repeat last", 0.70),
        _h(3, "open checklist", 0.77),
    )


def sterile_round() -> tuple[DecodeHypothesis, ...]:
    """Clinic decode: query/dictate mix, moderate confidence."""
    return (
        _h(0, "status report", 0.79),
        _h(1, "dictate note", 0.83),
        _h(2, "confirm reading", 0.74),
    )


def degraded_signal() -> tuple[DecodeHypothesis, ...]:
    """Weak-contact decode: low confidence, mostly unclassified."""
    return (
        _h(0, "muffled phrase", 0.31),
        _h(1, "emergency", 0.58),
        _h(2, "unintelligible", 0.22),
    )


PROFILES: dict[str, Callable[[], tuple[DecodeHypothesis, ...]]] = {
    "clean_commands": clean_commands,
    "noisy_plant": noisy_plant,
    "sterile_round": sterile_round,
    "degraded_signal": degraded_signal,
}


@dataclass(frozen=True)
class DecodeCase:
    """One benchmark case: a session fixture × a decoder profile."""

    name: str
    session: SessionSpec
    profile: str


CASES: tuple[DecodeCase, ...] = (
    DecodeCase("factory-clean", SESSIONS[0], "clean_commands"),
    DecodeCase("factory-noisy", SESSIONS[0], "noisy_plant"),
    DecodeCase("clinic-round", SESSIONS[1], "sterile_round"),
    DecodeCase("field-degraded", SESSIONS[2], "degraded_signal"),
    DecodeCase("consumer-clean", SESSIONS[3], "clean_commands"),
)


def signal_refs_for(hypotheses: tuple[DecodeHypothesis, ...], channel_count: int) -> tuple[SignalRef, ...]:
    """One hash-referenced signal window per hypothesis — deterministically
    hashed from the window bounds so refs are reproducible."""
    return tuple(
        SignalRef(
            window=SignalWindow(h.window_start_ms, h.window_end_ms),
            signal_hash=f"{h.window_start_ms:032x}{h.window_end_ms:032x}",
            channel_count=channel_count,
        )
        for h in hypotheses
    )
