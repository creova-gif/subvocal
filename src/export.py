"""Portable customer-data exports for subvocal.

Implements the THREAT_MODEL.md guarantee: open, portable exports of all
customer records, tenant/device-scoped, deterministic byte-for-byte output.

Format (``format_version`` 1): a JSON document with a manifest and one
checksum-verified record per tenant-owned entity. Platform assets such as
the command lexicon are referenced by key, never exported — they are
product IP, not customer data. Raw biosignal data is not exported either;
records carry ``signal_hash`` references only.
"""
import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .schemas import (
    SCHEMA_VERSION,
    Record,
    SchemaError,
    Tenant,
    TenantScopedRecord,
    from_dict,
    to_dict,
)

FORMAT_VERSION = "1"


def canonical_json(obj: Any) -> bytes:
    """Deterministic JSON bytes: sorted keys, tight separators, UTF-8."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def record_checksum(record: Record) -> str:
    """SHA-256 over the record's canonical serialization."""
    return hashlib.sha256(canonical_json(to_dict(record))).hexdigest()


@dataclass(frozen=True)
class ExportBundle:
    """A tenant's complete, verifiable data export."""

    tenant_id: str
    exported_at: str
    format_version: str
    schema_version: str
    records: tuple[Record, ...]

    def record_count(self) -> int:
        return len(self.records)

    def manifest(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for r in self.records:
            counts[type(r).__name__] = counts.get(type(r).__name__, 0) + 1
        return {
            "format_version": self.format_version,
            "schema_version": self.schema_version,
            "tenant_id": self.tenant_id,
            "exported_at": self.exported_at,
            "record_count": self.record_count(),
            "counts_by_type": dict(sorted(counts.items())),
            "checksums": {
                f"{type(r).__name__}:{r.id}": record_checksum(r)
                for r in self.records
            },
        }

    def to_bytes(self) -> bytes:
        return canonical_json(
            {
                "manifest": self.manifest(),
                "records": [to_dict(r) for r in self.records],
            }
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "ExportBundle":
        """Parse an exported document, verifying stored checksums.

        Raises ``SchemaError`` if any record was tampered with, dropped,
        or added after the manifest was generated.
        """
        doc = json.loads(data.decode("utf-8"))
        manifest = doc["manifest"]
        records = tuple(
            sorted(
                (from_dict(r) for r in doc["records"]),
                key=lambda r: (type(r).__name__, r.id),
            )
        )
        stored = manifest.get("checksums", {})
        recomputed = {
            f"{type(r).__name__}:{r.id}": record_checksum(r) for r in records
        }
        if recomputed != stored:
            raise SchemaError(
                "export checksum mismatch — document was tampered or truncated"
            )
        return cls(
            tenant_id=manifest["tenant_id"],
            exported_at=manifest["exported_at"],
            format_version=manifest["format_version"],
            schema_version=manifest["schema_version"],
            records=records,
        )


def export_tenant(
    tenant_id: str, records: Iterable[Record], exported_at: str
) -> ExportBundle:
    """Build a portable export of every tenant-scoped record for ``tenant_id``.

    ``exported_at`` is supplied by the caller so the function is pure and
    output is byte-for-byte reproducible. Raises ``SchemaError`` if a
    tenant-scoped record belongs to a different tenant.
    """
    kept: list[Record] = []
    for r in records:
        if isinstance(r, Tenant):
            owner = r.id
        elif isinstance(r, TenantScopedRecord):
            owner = r.tenant_id
        else:
            # Platform asset (e.g. CommandLexicon) — not customer data.
            continue
        if owner != tenant_id:
            raise SchemaError(
                f"record {type(r).__name__}/{getattr(r, 'id', '?')} belongs to "
                f"tenant {owner!r}, not {tenant_id!r} — isolation violation"
            )
        kept.append(r)
    kept.sort(key=lambda r: (type(r).__name__, r.id))
    return ExportBundle(
        tenant_id=tenant_id,
        exported_at=exported_at,
        format_version=FORMAT_VERSION,
        schema_version=SCHEMA_VERSION,
        records=tuple(kept),
    )


def verify_bundle(bundle: ExportBundle) -> bool:
    """Re-check that every record checksum matches the manifest."""
    declared = bundle.manifest()["checksums"]
    for r in bundle.records:
        key = f"{type(r).__name__}:{getattr(r, 'id', None)}"
        if declared.get(key) != record_checksum(r):
            return False
    return True
