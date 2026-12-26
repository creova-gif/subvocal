"""Customer-data reuse gate — THREAT_MODEL control #1 (Day 4).

"Zero unauthorized customer data reuse for model training." Every
record offered to a training/eval pipeline must pass
``assert_training_permitted``:

- ``synthetic`` / ``laboratory`` tagged artifacts: always permitted
  (fabricated or consented bench data carries no customer data).
- ``pilot`` / ``production``: permitted only with explicit, recorded
  tenant consent.

The gate is deliberately conservative — no tag, no consent, no reuse.
"""
from dataclasses import dataclass
from typing import Any

from src.schemas import ResultTag, SchemaError, Tenant


class DataReuseError(Exception):
    """Raised when a record may not be reused for training."""


@dataclass(frozen=True)
class TrainingConsent:
    """Recorded tenant consent for data reuse."""

    tenant_id: str
    granted: bool
    scope: str
    recorded_at: str

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.scope or not self.recorded_at:
            raise SchemaError("consent requires tenant_id, scope, recorded_at")


_OPEN_TAGS = frozenset({ResultTag.SYNTHETIC, ResultTag.LABORATORY})


def assert_training_permitted(
    record: Any,
    consent: TrainingConsent | None = None,
) -> None:
    """Raise ``DataReuseError`` unless the record may feed training."""
    tag = getattr(record, "result_tag", None)
    if tag in _OPEN_TAGS:
        return
    tenant_id = record.id if isinstance(record, Tenant) else getattr(
        record, "tenant_id", None
    )
    if consent is None or not consent.granted:
        raise DataReuseError(
            "record is not tagged synthetic/laboratory and no consent "
            "is recorded — reuse denied"
        )
    if tenant_id is not None and consent.tenant_id != tenant_id:
        raise DataReuseError(
            f"consent is scoped to {consent.tenant_id}, not {tenant_id}"
        )
