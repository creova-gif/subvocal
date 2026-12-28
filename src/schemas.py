"""Core domain schemas for subvocal.

Stdlib-only, frozen dataclasses. Every record is JSON-serializable via
``to_dict``/``from_dict`` so customer data stays portable per
docs/THREAT_MODEL.md. Evaluation artifacts carry a ``ResultTag`` per
docs/evaluation/EVALUATION_METHODOLOGY.md. Raw biosignal data is never
persisted in core records — signals are referenced by hash only.
"""
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from typing import Any, ClassVar, cast, get_args


class SchemaError(ValueError):
    """Raised when a record fails contract validation."""


class ResultTag(str, Enum):
    """Evidence grade for every measured result (EVALUATION_METHODOLOGY.md)."""

    SYNTHETIC = "synthetic"
    LABORATORY = "laboratory"
    PILOT = "pilot"
    PRODUCTION = "production"


class Environment(str, Enum):
    """Deployment contexts for the silent-speech wedge (PROJECT_SPEC.md §1, §3)."""

    FACTORY = "factory"
    CLINIC = "clinic"
    FIELD_OPS = "field_ops"
    CONSUMER = "consumer"


class ElectrodeSite(str, Enum):
    """Jaw/neck EMG electrode placements on the sensor patch."""

    MASSETER_L = "masseter_l"
    MASSETER_R = "masseter_r"
    TEMPORALIS = "temporalis"
    SUPRAHYOID = "suprahyoid"
    PLATYSMA = "platysma"


class SessionStatus(str, Enum):
    CAPTURING = "capturing"
    CLOSED = "closed"
    DECODED = "decoded"
    DISCARDED = "discarded"


class DecoderProfile(str, Enum):
    """Decoder capability tiers. OSS ships ``BASELINE_EN_COMMANDS``; the
    multilingual transfer and per-user calibration profiles are ee/ tiers."""

    BASELINE_EN_COMMANDS = "baseline_en_commands"
    MULTILINGUAL_TRANSFER = "multilingual_transfer"
    CALIBRATED_USER = "calibrated_user"


class CommandKind(str, Enum):
    """Functional class of a silent agent command."""

    ACKNOWLEDGE = "acknowledge"
    QUERY = "query"
    NAVIGATE = "navigate"
    DICTATE = "dictate"
    EMERGENCY = "emergency"


SCHEMA_VERSION = "1.0.0"

MIN_SAMPLE_RATE_HZ = 250
MAX_SAMPLE_RATE_HZ = 8192


def _require(value: Any, name: str) -> None:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise SchemaError(f"{name} must be a non-empty value")


def _check_enum(value: Any, enum_type: type[Enum], name: str) -> None:
    if not isinstance(value, enum_type):
        raise SchemaError(f"{name} must be a {enum_type.__name__}, got {value!r}")


@dataclass(frozen=True)
class SignalWindow:
    """Half-open millisecond range inside a capture session."""

    start_ms: int
    end_ms: int

    def __post_init__(self) -> None:
        if self.start_ms < 0 or self.end_ms <= self.start_ms:
            raise SchemaError(
                f"invalid signal window ({self.start_ms}, {self.end_ms})"
            )


@dataclass(frozen=True)
class ChannelSpec:
    """One EMG channel on the patch: electrode site, gain, sample rate."""

    site: ElectrodeSite
    gain: float
    sample_rate_hz: int

    def __post_init__(self) -> None:
        _check_enum(self.site, ElectrodeSite, "site")
        if not (MIN_SAMPLE_RATE_HZ <= self.sample_rate_hz <= MAX_SAMPLE_RATE_HZ):
            raise SchemaError(
                f"sample_rate_hz {self.sample_rate_hz} outside "
                f"[{MIN_SAMPLE_RATE_HZ}, {MAX_SAMPLE_RATE_HZ}]"
            )
        if self.gain <= 0:
            raise SchemaError("gain must be > 0")


@dataclass(frozen=True)
class Tenant:
    id: str
    slug: str
    display_name: str
    created_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.slug, "slug")
        _require(self.created_at, "created_at")


@dataclass(frozen=True)
class Device:
    """A registered EMG sensor patch. Tenant/device isolation is enforced
    on export per docs/THREAT_MODEL.md."""

    id: str
    tenant_id: str
    serial: str
    hardware_rev: str
    firmware_version: str
    site_label: str
    enrolled_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.serial, "serial")
        _require(self.hardware_rev, "hardware_rev")
        _require(self.firmware_version, "firmware_version")
        _require(self.enrolled_at, "enrolled_at")


@dataclass(frozen=True)
class Wearer:
    """A person wearing the patch. PII stays in ``external_ref`` (HRIS,
    clinic MRN) — never expanded into core records."""

    id: str
    tenant_id: str
    external_ref: str
    display_name: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.external_ref, "external_ref")


@dataclass(frozen=True)
class SignalRef:
    """Reference to a window of raw EMG frames. ``signal_hash`` is the
    SHA-256 of the frame bytes; raw biosignal is never stored in core
    records (mirrors the payload_hash privacy rule for AI telemetry)."""

    window: SignalWindow
    signal_hash: str
    channel_count: int

    def __post_init__(self) -> None:
        _require(self.signal_hash, "signal_hash")
        if self.channel_count < 1:
            raise SchemaError("channel_count must be >= 1")


@dataclass(frozen=True)
class CaptureSession:
    """One EMG capture session on a device for a wearer."""

    id: str
    tenant_id: str
    device_id: str
    wearer_id: str
    environment: Environment
    channels: tuple[ChannelSpec, ...]
    status: SessionStatus
    started_at: str
    ended_at: str = ""

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.device_id, "device_id")
        _require(self.wearer_id, "wearer_id")
        _check_enum(self.environment, Environment, "environment")
        _check_enum(self.status, SessionStatus, "status")
        _require(self.started_at, "started_at")
        if not self.channels:
            raise SchemaError("session must record at least one channel")
        sites = [c.site for c in self.channels]
        if len(set(sites)) != len(sites):
            raise SchemaError("duplicate electrode sites in channel layout")
        if self.ended_at and self.ended_at < self.started_at:
            raise SchemaError("ended_at precedes started_at")


@dataclass(frozen=True)
class Utterance:
    """One decoded mouthed phrase: transcript hypothesis + optional
    agent-command interpretation over a signal window."""

    id: str
    tenant_id: str
    session_id: str
    window: SignalWindow
    transcript: str
    confidence: float
    command: CommandKind | None = None
    created_at: str = ""

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.session_id, "session_id")
        _require(self.transcript, "transcript")
        if not (0.0 <= self.confidence <= 1.0):
            raise SchemaError(f"confidence {self.confidence} outside [0, 1]")
        if self.command is not None:
            _check_enum(self.command, CommandKind, "command")


@dataclass(frozen=True)
class DecoderMetric:
    """One measured outcome on a decode run (e.g. word_accuracy,
    command_precision, latency_ms_p95)."""

    name: str
    value: float
    evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require(self.name, "name")


@dataclass(frozen=True)
class DecodeReport:
    """Deterministic decoder outcome for one capture session, tagged per
    the evaluation methodology."""

    id: str
    tenant_id: str
    session_id: str
    decoder_profile: DecoderProfile
    model_version: str
    metrics: tuple[DecoderMetric, ...]
    result_tag: ResultTag
    created_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.session_id, "session_id")
        _check_enum(self.decoder_profile, DecoderProfile, "decoder_profile")
        _require(self.model_version, "model_version")
        _check_enum(self.result_tag, ResultTag, "result_tag")
        _require(self.created_at, "created_at")
        names = [m.name for m in self.metrics]
        if len(set(names)) != len(names):
            raise SchemaError("duplicate metric names in report")


@dataclass(frozen=True)
class CommandLexicon:
    """The baseline silent-command vocabulary shipped with a decoder
    profile. Platform asset (proprietary-resources moat) — not
    tenant-owned, so it is referenced by key rather than exported."""

    id: str
    library_key: str
    version: int
    language: str
    decoder_profile: DecoderProfile
    commands: tuple[str, ...]
    result_tag: ResultTag = ResultTag.SYNTHETIC

    MIN_COMMANDS: ClassVar[int] = 1

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.library_key, "library_key")
        _require(self.language, "language")
        _check_enum(self.decoder_profile, DecoderProfile, "decoder_profile")
        _check_enum(self.result_tag, ResultTag, "result_tag")
        if self.version < 1:
            raise SchemaError("version must be >= 1")
        if len(self.commands) < self.MIN_COMMANDS:
            raise SchemaError("lexicon must contain at least one command")
        if any(not c.strip() for c in self.commands):
            raise SchemaError("commands must be non-empty")
        if len(set(self.commands)) != len(self.commands):
            raise SchemaError("duplicate commands in lexicon")


class InquiryKind(str, Enum):
    """What a public `/v1/inquiries` submitter is evaluating — keeps the
    intake channel useful for pilot triage without free-form tags."""

    PILOT = "pilot"
    PARTNERSHIP = "partnership"
    EVALUATION = "evaluation"
    OTHER = "other"


@dataclass(frozen=True)
class PartnerInquiry:
    """A public pilot/contact inquiry from the marketing surface.
    Tenant-less like Tenant/CommandLexicon — intake channel state, not
    engine domain. PII stays in the store; the audit chain only records
    that an inquiry arrived."""

    id: str
    name: str
    organization: str
    email: str
    interest: InquiryKind
    message: str
    created_at: str

    MAX_FIELD: ClassVar[int] = 320
    MAX_MESSAGE: ClassVar[int] = 5000

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.name, "name")
        _require(self.email, "email")
        _require(self.message, "message")
        _check_enum(self.interest, InquiryKind, "interest")
        _require(self.created_at, "created_at")
        for field, value in (
            ("id", self.id),
            ("name", self.name),
            ("organization", self.organization),
            ("email", self.email),
        ):
            if len(value) > self.MAX_FIELD:
                raise SchemaError(f"{field} exceeds {self.MAX_FIELD} chars")
        if len(self.message) > self.MAX_MESSAGE:
            raise SchemaError(f"message exceeds {self.MAX_MESSAGE} chars")


Record = (
    Tenant
    | Device
    | Wearer
    | CaptureSession
    | Utterance
    | DecodeReport
    | CommandLexicon
    | PartnerInquiry
)

TenantScopedRecord = Device | Wearer | CaptureSession | Utterance | DecodeReport
TENANT_SCOPED: tuple[type, ...] = get_args(TenantScopedRecord)


def _coerce(tp: Any, value: Any) -> Any:
    """Rebuild a hinted type from plain JSON values, recursively."""
    if tp is None or value is None:
        return value
    if isinstance(tp, type):
        if issubclass(tp, Enum):
            return tp(value)
        if is_dataclass(tp) and isinstance(value, dict):
            hints = _SUB_TYPES.get(tp.__name__, {})
            kwargs: dict[str, Any] = {}
            for f in fields(tp):
                if f.name.startswith("_") or f.name.isupper():
                    continue
                if f.name not in value:
                    raise SchemaError(f"{tp.__name__} missing field {f.name!r}")
                hint = hints.get(f.name)
                raw = value[f.name]
                if isinstance(raw, (list, tuple)):
                    kwargs[f.name] = (
                        tuple(_coerce(hint, i) for i in raw)
                        if hint is not None
                        else tuple(raw)
                    )
                else:
                    kwargs[f.name] = _coerce(hint, raw)
            return tp(**kwargs)
    return value


def to_dict(record: Record) -> dict[str, Any]:
    """Serialize a record to a JSON-safe dict with a ``type`` tag."""
    out: dict[str, Any] = {"type": type(record).__name__}
    for f in fields(record):
        if f.name.startswith("_") or f.name.isupper():
            continue
        v = getattr(record, f.name)
        if isinstance(v, Enum):
            v = v.value
        elif is_dataclass(v):
            v = to_dict(v)  # type: ignore[arg-type]
            v.pop("type", None)
        elif isinstance(v, tuple):
            v = [_enum_or_dict(i) for i in v]
        out[f.name] = v
    return out


def _enum_or_dict(item: Any) -> Any:
    if isinstance(item, Enum):
        return item.value
    if is_dataclass(item):
        d = to_dict(item)  # type: ignore[arg-type]
        d.pop("type", None)
        return d
    return item


_TYPE_MAP: dict[str, type] = {t.__name__: t for t in get_args(Record)}
_SUB_TYPES: dict[str, dict[str, type]] = {
    "SignalRef": {"window": SignalWindow},
    "ChannelSpec": {"site": ElectrodeSite},
    "CaptureSession": {
        "channels": ChannelSpec,
        "environment": Environment,
        "status": SessionStatus,
    },
    "Utterance": {"window": SignalWindow, "command": CommandKind},
    "DecodeReport": {
        "metrics": DecoderMetric,
        "decoder_profile": DecoderProfile,
        "result_tag": ResultTag,
    },
    "CommandLexicon": {
        "decoder_profile": DecoderProfile,
        "result_tag": ResultTag,
    },
}


def from_dict(data: dict[str, Any]) -> Record:
    """Deserialize a dict produced by ``to_dict`` back into a record."""
    type_name = data.get("type")
    tp = _TYPE_MAP.get(str(type_name))
    if tp is None:
        raise SchemaError(f"unknown record type {type_name!r}")
    return cast(Record, _coerce(tp, data))


def field_names(tp: type) -> tuple[str, ...]:
    """Serializable field names for a record type (used by exporters/tests)."""
    return tuple(
        f.name for f in fields(tp) if not f.name.startswith("_") and not f.name.isupper()
    )
