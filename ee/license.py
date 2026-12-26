"""Commercial license gate for subvocal ``/ee`` features (Day 4).

Open-core boundary per ADR-001: enterprise features activate only
behind explicit configuration and license verification, never by
default and never inside ``src/``.

License tokens are offline-verifiable: ``b64url(payload).signature``
where ``payload`` is canonical JSON and ``signature`` is
HMAC-SHA256(payload, vendor secret). The secret lives in deployment
configuration — never in this repository (THREAT_MODEL: zero
hardcoded secrets). Verification is deterministic; expiry is checked
against a caller-supplied ``now``.
"""
import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from enum import Enum


class LicenseError(Exception):
    """Raised when a license is absent, invalid, or lacks entitlement."""


class Tier(str, Enum):
    """Pricing tiers from PROJECT_SPEC.md §4."""

    DEVELOPER = "developer"
    ENTERPRISE = "enterprise"


class Feature(str, Enum):
    """Commercial surfaces from PROJECT_SPEC.md §4."""

    MULTILINGUAL_DECODERS = "multilingual_decoders"
    CALIBRATED_PROFILES = "calibrated_profiles"
    OEM_COMPLIANCE = "oem_compliance"


TIER_FEATURES: dict[Tier, frozenset[Feature]] = {
    Tier.DEVELOPER: frozenset({Feature.MULTILINGUAL_DECODERS}),
    Tier.ENTERPRISE: frozenset(Feature),
}


@dataclass(frozen=True)
class License:
    licensee: str
    tier: Tier
    issued_at: str
    expires_at: str

    def features(self) -> frozenset[Feature]:
        return TIER_FEATURES[self.tier]

    def has(self, feature: Feature) -> bool:
        return feature in self.features()


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64d(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _canonical(payload: dict) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _sign(payload_b64: str, secret: str) -> str:
    return hmac.new(
        secret.encode(), payload_b64.encode(), hashlib.sha256
    ).hexdigest()


def issue_license(
    *, licensee: str, tier: Tier, issued_at: str, expires_at: str, secret: str
) -> str:
    """Mint a signed license token. Vendor-side only."""
    payload = {
        "licensee": licensee,
        "tier": tier.value,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "v": 1,
    }
    payload_b64 = _b64e(_canonical(payload))
    return f"{payload_b64}.{_sign(payload_b64, secret)}"


def verify_license(token: str, secret: str, *, now: str) -> License:
    """Verify a token's signature and expiry. Deterministic, offline."""
    if not secret:
        raise LicenseError("no license secret configured")
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError:
        raise LicenseError("malformed license token") from None
    if not hmac.compare_digest(signature, _sign(payload_b64, secret)):
        raise LicenseError("license signature mismatch")
    try:
        payload = json.loads(_b64d(payload_b64))
        tier = Tier(payload["tier"])
        expires_at = str(payload["expires_at"])
        lic = License(
            licensee=str(payload["licensee"]),
            tier=tier,
            issued_at=str(payload["issued_at"]),
            expires_at=expires_at,
        )
    except (ValueError, KeyError, TypeError) as e:
        raise LicenseError(f"invalid license payload: {e}") from e
    if expires_at <= now:
        raise LicenseError(f"license expired {expires_at}")
    return lic


def require_feature(license: License | None, feature: Feature) -> License:
    """Gate an ``/ee`` operation. Returns the license on success."""
    if license is None:
        raise LicenseError(f"{feature.value} requires a license")
    if not license.has(feature):
        raise LicenseError(
            f"{feature.value} requires enterprise entitlement "
            f"(tier={license.tier.value})"
        )
    return license
