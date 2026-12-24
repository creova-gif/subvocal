"""Starter core module for subvocal."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProductManifest:
    slug: str = 'subvocal'
    brand: str = 'Subvocal'
    license_model: str = 'open-core'
    primary_moats: tuple[str, ...] = ('proprietary_resources', 'counter_positioning', 'scale_economies')


def get_manifest() -> ProductManifest:
    return ProductManifest()


def verify_governance_files(repo_root: Path) -> bool:
    req = ["AGENTS.md","CLAUDE.md","PROJECT_SPEC.md","docs/MOAT.md","docs/THREAT_MODEL.md","docs/strategy/moat_register.yaml"]
    return all((repo_root / r).is_file() for r in req)
