"""Caller auth tokens for the API (M2->M3).

Same offline-verifiable format as ``srv.share`` tokens:
``b64url(canonical_payload).hmac_sha256(payload, secret)``, verified
against the deployment's ``SUBVOCAL_API_SECRET``. The ``kind`` tag
separates this domain from license and share tokens — a token minted
for one purpose can never be replayed as another.

A caller token carries:

- ``actor`` — the identity written into the audit chain. When auth is
  required the token, not the ``X-Actor`` header, is the actor source:
  clients can no longer assert an arbitrary identity.
- ``tenant_id`` — org scope. ``null`` marks an **admin** caller that
  may provision tenants and read across organizations; a concrete id
  marks an **operator** bound to that tenant.
- ``role`` — ``"admin"`` or ``"operator"``; kept explicit so a future
  role (e.g. read-only) doesn't have to overload ``tenant_id``.

Tokens are minted vendor-side with ``python -m srv.mint_caller``.
"""
import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime

ROLES = ("admin", "operator")


class AuthError(Exception):
    """Raised when a caller token is malformed or fails verification."""


@dataclass(frozen=True)
class Caller:
    """The verified identity behind an authenticated request.

    ``tenant_id=None`` means the caller is admin-scoped (cross-tenant);
    a concrete id is an operator bound to that tenant.
    """

    actor: str
    tenant_id: str | None
    role: str

    def is_admin(self) -> bool:
        return self.role == "admin" and self.tenant_id is None

    def sees(self, tenant_id: str) -> bool:
        """Whether this caller may touch resources of ``tenant_id``."""
        return self.tenant_id is None or self.tenant_id == tenant_id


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


def _is_expired(expires_at: str, now: str) -> bool:
    return expires_at <= now


def mint_caller_token(
    *,
    actor: str,
    tenant_id: str | None,
    role: str,
    issued_at: str,
    expires_at: str,
    secret: str,
) -> str:
    """Mint a caller token. Deterministic for the same inputs."""
    if not secret:
        raise AuthError("no auth secret configured")
    if role not in ROLES:
        raise AuthError(f"unknown role {role!r}")
    if role == "admin" and tenant_id is not None:
        raise AuthError("admin tokens are cross-tenant: tenant_id must be unset")
    if role == "operator" and not tenant_id:
        raise AuthError("operator tokens require a tenant_id")
    if _is_expired(expires_at, issued_at):
        raise AuthError("expires_at must be after issued_at")
    payload = {
        "kind": "caller",
        "actor": actor,
        "tenant_id": tenant_id,
        "role": role,
        "issued_at": issued_at,
        "expires_at": expires_at,
    }
    payload_b64 = _b64e(_canonical(payload))
    return f"{payload_b64}.{_sign(payload_b64, secret)}"


def caller_token_digest(token: str) -> str:
    """SHA-256 of the literal token string — the revocation key
    (ADR-018). Digests, not tokens, are what the store holds."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def inspect_caller_token(token: str, secret: str) -> dict:
    """Signature-verified payload without expiry enforcement —
    revocation bookkeeping needs the actor even of an already-expired
    token. Raises ``AuthError`` on any structural/signature problem."""
    if not secret:
        raise AuthError("no auth secret configured")
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError:
        raise AuthError("malformed caller token") from None
    if not hmac.compare_digest(signature, _sign(payload_b64, secret)):
        raise AuthError("caller signature mismatch")
    try:
        payload = json.loads(_b64d(payload_b64))
        if payload.get("kind") != "caller":
            raise AuthError("not a caller token")
        return dict(payload)
    except (ValueError, KeyError, TypeError) as e:
        raise AuthError(f"invalid caller payload: {e}") from e


def verify_caller_token(
    token: str, secret: str, *, now: str | None = None
) -> Caller:
    """Verify a caller token; returns the ``Caller`` it represents."""
    payload = inspect_caller_token(token, secret)
    try:
        caller = Caller(
            actor=str(payload["actor"]),
            tenant_id=(
                str(payload["tenant_id"])
                if payload.get("tenant_id") is not None
                else None
            ),
            role=str(payload["role"]),
        )
        if caller.role not in ROLES:
            raise AuthError(f"unknown role {caller.role!r}")
        if caller.role == "admin" and caller.tenant_id is not None:
            raise AuthError("admin tokens are cross-tenant")
        if caller.role == "operator" and not caller.tenant_id:
            raise AuthError("operator tokens require a tenant_id")
        expires_at = str(payload["expires_at"])
    except (ValueError, KeyError, TypeError) as e:
        raise AuthError(f"invalid caller payload: {e}") from e
    moment = now or datetime.now(UTC).isoformat()
    if _is_expired(expires_at, moment):
        raise AuthError("caller token expired")
    return caller
