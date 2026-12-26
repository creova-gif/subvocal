"""Multilingual command packs — the ``/ee`` decoder tier.

A ``LanguagePack`` bundles a verified ``CommandLexicon`` for one
language — the multilingual transfer-learning surface from
PROJECT_SPEC.md §4. Installing one requires
``Feature.MULTILINGUAL_DECODERS`` and commits an audit event, so
enterprise entitlements stay on the same deterministic gates as core
actions.
"""
from dataclasses import dataclass

from ee.license import Feature, License, LicenseError, require_feature
from src.engine import Engine
from src.schemas import CommandLexicon, SchemaError


@dataclass(frozen=True)
class LanguagePack:
    """A verified command lexicon for one language."""

    key: str
    language: str
    verified_by: str
    evidence: str
    lexicon: CommandLexicon

    def __post_init__(self) -> None:
        if not self.key or not self.language or not self.verified_by or not self.evidence:
            raise SchemaError(
                "pack requires key, language, verified_by and evidence"
            )
        if self.lexicon.language != self.language:
            raise SchemaError(
                f"pack language {self.language!r} != lexicon language "
                f"{self.lexicon.language!r}"
            )


def install_pack(
    engine: Engine,
    pack: LanguagePack,
    license: License | None,
    *,
    at: str,
    actor: str,
) -> CommandLexicon:
    """Register the pack's lexicon into ``engine``, gated on entitlement.

    Atomic-by-construction: a conflicting lexicon id raises before any
    registration is attempted.
    """
    lic = require_feature(license, Feature.MULTILINGUAL_DECODERS)
    existing = engine.lexicons.get(pack.lexicon.id)
    if existing is not None and existing != pack.lexicon:
        raise LicenseError(
            f"pack {pack.key} conflicts on lexicon id {pack.lexicon.id}"
        )
    engine.register_lexicon(pack.lexicon, at=at, actor=actor)
    engine.audit.append(
        at=at,
        actor=actor,
        action="ee.lexicon.installed",
        entity_type="LanguagePack",
        entity_id=pack.key,
        tenant_id="",
        payload={
            "language": pack.language,
            "lexicon_id": pack.lexicon.id,
            "commands": str(len(pack.lexicon.commands)),
            "verified_by": pack.verified_by,
            "licensee": lic.licensee,
        },
    )
    return pack.lexicon
