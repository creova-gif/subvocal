"""Stdlib HTTP API for the subvocal engine (M2->M3).

Zero third-party deps: ``http.server`` + ``urllib`` test clients. The
engine stays pure — this layer parses wire docs through
``src.schemas.from_dict``, calls the engine, and writes results through
a ``srv.store.Store``. Cross-tenant session attempts are rejected
inside the engine's ``open_session`` isolation check; /ee pack installs
gate on an offline license token (``X-License``).

Caller auth (ADR-014) is opt-in: ``SUBVOCAL_API_AUTH=required`` (or
``--require-auth``) makes every non-public route demand an
``Authorization: Bearer`` caller token minted by
``python -m srv.mint_caller``. The token is the actor source — the
``X-Actor`` header is ignored once auth is on. Public-by-design routes
(``GET /healthz``, ``GET /v1/share/{token}``) stay open.

Run (memory store):   python -m srv.api --port 8321
Run (postgres):       python -m srv.run_pg --dsn "..." --port 8321
"""
import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.request
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs
from uuid import uuid4

from ee.calibration import CalibrationRound, calibrate
from ee.license import (
    Feature,
    LicenseError,
    require_feature,
    verify_license,
)
from ee.packs import LanguagePack, install_pack
from src.audit import GENESIS_DIGEST, AuditEvent
from src.engine import DecodeHypothesis, Engine, EngineError
from src.export import export_tenant
from src.schemas import (
    CommandKind,
    DecoderProfile,
    InquiryKind,
    PartnerInquiry,
    ResultTag,
    SchemaError,
    SignalRef,
    SignalWindow,
    from_dict,
    to_dict,
)
from srv.auth import (
    AuthError,
    Caller,
    caller_token_digest,
    inspect_caller_token,
    verify_caller_token,
)
from srv.share import (
    ShareError,
    mint_share_token,
    proof_of_decode_doc,
    verify_share_token,
)
from srv.store import MemoryStore, RevokedToken, Store


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _new_events(engine: Engine, since: int) -> tuple[AuditEvent, ...]:
    return tuple(list(engine.audit)[since:])


def _post_json(url: str, doc: dict[str, Any]) -> None:
    """Fire the inquiry webhook (ADR-018). Runs on a daemon thread —
    failures log and move on; the intake's 201 is already served."""
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(doc).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception as e:  # noqa: BLE001 — sink failures must not propagate
        print(f"inquiry webhook failed: {e}", file=sys.stderr)


def _bump(app: "_App", name: str) -> None:
    """Counter bump — always called with app.lock held."""
    app.metrics[name] = app.metrics.get(name, 0) + 1


class _App:
    """Holds engine + store; each handler runs under a lock."""

    def __init__(
        self,
        store: Store,
        secret: str | None = None,
        auth_required: bool = False,
        inquiry_webhook: str | None = None,
    ) -> None:
        self.engine = Engine()
        self.store = store
        self.auth_required = auth_required
        # restart durability: rebuild engine state from the store.
        # Corrupt rows break the audit chain / referential checks and
        # fail boot loudly — drifted state is never served.
        state = store.load_state()
        self.engine.hydrate(
            devices=state.devices,
            lexicons=state.lexicons,
            sessions=state.sessions,
            signal_refs=state.signal_refs,
            utterances=state.utterances,
            reports=state.reports,
            audit_events=state.audit_events,
        )
        self.secret = secret
        self.lock = threading.Lock()
        # sliding-window limiter for the one public write surface
        self._inquiry_hits: dict[str, list[float]] = {}
        # ADR-018: optional inquiry notification sink — env
        # SUBVOCAL_INQUIRY_WEBHOOK or an explicit override (tests).
        self.inquiry_webhook = inquiry_webhook or os.environ.get(
            "SUBVOCAL_INQUIRY_WEBHOOK"
        )
        # in-process counters for GET /v1/metrics (ops surface — a
        # monitoring sink scrapes this; no external deps)
        self.metrics: dict[str, int] = {}
        self.started_at = time.time()

    # -- operations (called under self.lock) ----------------------------

    def _write_record(self, kind: str, doc: dict[str, Any],
                      at: str, actor: str):
        since = len(self.engine.audit)
        if kind == "Device":
            dev = _typed(doc, "Device")
            # org-boundary check — same posture as open_session's
            # wearer/tenant lookup so MemoryStore and PostgresStore
            # (whose FK would fail the insert) answer identically.
            if self.store.get_tenant(dev.tenant_id) is None:
                raise ApiError(404, f"unknown tenant {dev.tenant_id}")
            dev = self.engine.enroll_device(dev, at=at, actor=actor)
            self.store.append_audit(_new_events(self.engine, since))
            self.store.put_device(dev)
            return dev
        if kind == "CommandLexicon":
            lex = self.engine.register_lexicon(
                _typed(doc, "CommandLexicon"), at=at, actor=actor
            )
            self.store.append_audit(_new_events(self.engine, since))
            self.store.put_lexicon(lex)
            return lex
        raise ApiError(400, f"unknown record kind {kind}")

    def _provision(self, kind: str, doc: dict[str, Any],
                   at: str, actor: str):
        """Org-row writes (tenants/wearers) — store-side state the
        engine never models; audit is appended directly, same posture
        as calibration rounds. Re-posting identical content is
        idempotent; conflicting content for an existing id 409s."""
        if kind == "Tenant":
            t = _typed(doc, "Tenant")
            existing = self.store.get_tenant(t.id)
            if existing is not None:
                if existing == t:
                    return existing
                raise ApiError(
                    409, f"tenant {t.id} already provisioned "
                    "with different content"
                )
            since = len(self.engine.audit)
            self.engine.audit.append(
                at=at, actor=actor,
                action="tenant.provisioned",
                entity_type="Tenant", entity_id=t.id,
                tenant_id=t.id,
                payload={"slug": t.slug},
            )
            self.store.append_audit(_new_events(self.engine, since))
            self.store.put_tenant(t)
            return t
        if kind == "Wearer":
            w = _typed(doc, "Wearer")
            if self.store.get_tenant(w.tenant_id) is None:
                raise ApiError(404, f"unknown tenant {w.tenant_id}")
            existing_w = self.store.get_wearer(w.id)
            if existing_w is not None:
                if existing_w == w:
                    return existing_w
                raise ApiError(
                    409, f"wearer {w.id} already provisioned "
                    "with different content"
                )
            since = len(self.engine.audit)
            self.engine.audit.append(
                at=at, actor=actor,
                action="wearer.enrolled",
                entity_type="Wearer", entity_id=w.id,
                tenant_id=w.tenant_id,
                payload={"external_ref": w.external_ref},
            )
            self.store.append_audit(_new_events(self.engine, since))
            self.store.put_wearer(w)
            return w
        raise ApiError(400, f"unknown provisioning kind {kind}")

    # -- offboarding & erasure (compliance: lifecycle end) -----------
    # Audit-first posture: the event lands on the hash chain, then the
    # cascade removes content — the chain keeps tenant_id references
    # (ids, not personal data) so evidence survives deletion.

    def _evict_session(self, sid: str) -> None:
        self.engine.sessions.pop(sid, None)
        self.engine.signal_refs.pop(sid, None)
        for coll in (self.engine.utterances, self.engine.reports):
            for rid in [
                k for k, r in coll.items() if r.session_id == sid
            ]:
                coll.pop(rid, None)

    def _evict_tenant(self, tenant_id: str) -> None:
        for sid in [
            s.id for s in self.engine.sessions.values()
            if s.tenant_id == tenant_id
        ]:
            self._evict_session(sid)
        for did in [
            d.id for d in self.engine.devices.values()
            if d.tenant_id == tenant_id
        ]:
            self.engine.devices.pop(did, None)

    def offboard_tenant(
        self, tenant_id: str, actor: str, at: str
    ) -> dict[str, Any]:
        """Full tenant dissolution (admin): cascade data rows, keep the
        audit chain, evict engine state. Idempotent shape — a missing
        tenant is a 404, not a silent 200."""
        if self.store.get_tenant(tenant_id) is None:
            raise ApiError(404, f"unknown tenant {tenant_id}")
        counts = self.store.delete_tenant(tenant_id)
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=at, actor=actor, action="tenant.offboarded",
            entity_type="Tenant", entity_id=tenant_id,
            tenant_id=tenant_id,
            payload={k: str(v) for k, v in sorted(counts.items())},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self._evict_tenant(tenant_id)
        return {"offboarded": tenant_id, "removed": counts}

    def erase_wearer(
        self, wearer_id: str, actor: str, at: str
    ) -> dict[str, Any]:
        """Data-subject erasure: wearer + their session subtree."""
        w = self.store.get_wearer(wearer_id)
        if w is None:
            raise ApiError(404, f"unknown wearer {wearer_id}")
        counts = self.store.delete_wearer(wearer_id)
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=at, actor=actor, action="wearer.erased",
            entity_type="Wearer", entity_id=wearer_id,
            tenant_id=w.tenant_id,
            payload={k: str(v) for k, v in sorted(counts.items())},
        )
        self.store.append_audit(_new_events(self.engine, since))
        for sid in [
            s.id for s in self.engine.sessions.values()
            if s.wearer_id == wearer_id
        ]:
            self._evict_session(sid)
        return {"erased": wearer_id, "removed": counts}

    def erase_inquiry(
        self, inquiry_id: str, actor: str, at: str
    ) -> dict[str, Any]:
        """PII erasure on the partner-intake record."""
        if not self.store.delete_inquiry(inquiry_id):
            raise ApiError(404, f"unknown inquiry {inquiry_id}")
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=at, actor=actor, action="inquiry.erased",
            entity_type="PartnerInquiry", entity_id=inquiry_id,
            tenant_id="platform",
            payload={},
        )
        self.store.append_audit(_new_events(self.engine, since))
        return {"erased": inquiry_id}

    def export_tenant_state(
        self, tenant_id: str, actor: str, at: str
    ) -> dict[str, Any]:
        """HTTP surface for src.export — the portability/exit right.
        Bundle carries per-record SHA-256 checksums."""
        tenant = self.store.get_tenant(tenant_id)
        if tenant is None:
            raise ApiError(404, f"unknown tenant {tenant_id}")
        records: list[Any] = [tenant]
        records += self.store.list_wearers(tenant_id)
        records += [
            d for d in self.engine.devices.values()
            if d.tenant_id == tenant_id
        ]
        records += [
            s for s in self.engine.sessions.values()
            if s.tenant_id == tenant_id
        ]
        records += [
            u for u in self.engine.utterances.values()
            if u.tenant_id == tenant_id
        ]
        records += [
            r for r in self.engine.reports.values()
            if r.tenant_id == tenant_id
        ]
        bundle = export_tenant(tenant_id, records, at)
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=at, actor=actor, action="tenant.exported",
            entity_type="Tenant", entity_id=tenant_id,
            tenant_id=tenant_id,
            payload={"record_count": str(bundle.record_count())},
        )
        self.store.append_audit(_new_events(self.engine, since))
        doc: dict[str, Any] = json.loads(bundle.to_bytes().decode("utf-8"))
        return doc

    def _require_org_row(self, tenant_id: str, wearer_id: str) -> None:
        """open_session references must exist — the same check the
        Postgres FK would do, enforced here so MemoryStore and
        PostgresStore answer identically (404 unknown, 409 isolation)."""
        if self.store.get_tenant(tenant_id) is None:
            raise ApiError(404, f"unknown tenant {tenant_id}")
        wearer = self.store.get_wearer(wearer_id)
        if wearer is None:
            raise ApiError(404, f"unknown wearer {wearer_id}")
        if wearer.tenant_id != tenant_id:
            raise ApiError(
                409,
                f"wearer {wearer_id} belongs to tenant "
                f"{wearer.tenant_id!r}, not {tenant_id!r} "
                "— isolation violation",
            )

    def open_session(self, body: dict[str, Any], actor: str):
        for k in ("tenant_id", "device_id", "wearer_id",
                  "environment", "channels", "started_at"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        channels_doc = {"type": "CaptureSession",
                        "id": "x", "tenant_id": "x", "device_id": "x",
                        "wearer_id": "x",
                        "environment": str(body["environment"]),
                        "channels": body["channels"],
                        "status": "capturing",
                        "started_at": "x", "ended_at": ""}
        # channel specs share the session wire shape — coerce via a
        # throwaway doc so enum + validation rules stay centralized
        sess_probe = _typed(channels_doc, "CaptureSession")
        self._require_org_row(
            str(body["tenant_id"]), str(body["wearer_id"])
        )
        since = len(self.engine.audit)
        sess = self.engine.open_session(
            tenant_id=str(body["tenant_id"]),
            device_id=str(body["device_id"]),
            wearer_id=str(body["wearer_id"]),
            environment=sess_probe.environment,
            channels=sess_probe.channels,
            started_at=str(body["started_at"]),
            actor=actor,
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_session(sess)
        return sess

    def close_session(self, session_id: str, body: dict[str, Any],
                      actor: str):
        for k in ("signal_refs", "ended_at"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        refs_raw = body["signal_refs"]
        if not isinstance(refs_raw, list):
            raise ApiError(400, "signal_refs must be a list")
        refs: list[SignalRef] = []
        for i, r in enumerate(refs_raw):
            if not isinstance(r, dict) or not isinstance(
                r.get("window"), dict
            ):
                raise ApiError(400, f"signal_refs[{i}] must be an object")
            try:
                w = r["window"]
                refs.append(SignalRef(
                    window=SignalWindow(
                        int(w["start_ms"]), int(w["end_ms"])
                    ),
                    signal_hash=str(r["signal_hash"]),
                    channel_count=int(r["channel_count"]),
                ))
            except (KeyError, TypeError, ValueError) as e:
                raise ApiError(
                    400, f"signal_refs[{i}] invalid: {e}"
                ) from e
        since = len(self.engine.audit)
        sess = self.engine.close_session(
            session_id,
            signal_refs=tuple(refs),
            ended_at=str(body["ended_at"]),
            actor=actor,
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_session(sess)
        self.store.put_signal_refs(sess.id, tuple(refs))
        return sess

    def decode(self, session_id: str, body: dict[str, Any], actor: str):
        for k in ("decoder_profile", "model_version",
                  "lexicon_id", "hypotheses", "created_at"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        hyps_raw = body["hypotheses"]
        if not isinstance(hyps_raw, list):
            raise ApiError(400, "hypotheses must be a list")
        hyps: list[DecodeHypothesis] = []
        for i, h in enumerate(hyps_raw):
            if not isinstance(h, dict):
                raise ApiError(400, f"hypotheses[{i}] must be an object")
            try:
                hyps.append(DecodeHypothesis(
                    window_start_ms=int(h["window_start_ms"]),
                    window_end_ms=int(h["window_end_ms"]),
                    transcript=str(h["transcript"]),
                    confidence=float(h["confidence"]),
                ))
            except (KeyError, TypeError, ValueError) as e:
                raise ApiError(
                    400, f"hypotheses[{i}] invalid: {e}"
                ) from e
        since = len(self.engine.audit)
        report = self.engine.decode(
            session_id,
            decoder_profile=_enum(
                DecoderProfile,
                str(body["decoder_profile"]), "decoder_profile",
            ),
            model_version=str(body["model_version"]),
            lexicon_id=str(body["lexicon_id"]),
            hypotheses=tuple(hyps),
            created_at=str(body["created_at"]),
            actor=actor,
            result_tag=_enum(
                ResultTag,
                str(body.get("result_tag", "synthetic")), "result_tag",
            ),
        )
        self.store.append_audit(_new_events(self.engine, since))
        for u in report_utterances(self.engine, report):
            self.store.put_utterance(u)
        self.store.put_report(report)
        self.store.put_session(self.engine.sessions[session_id])
        return report

    def install_pack(self, body: dict[str, Any], actor: str,
                     license_token: str):
        record = body.get("record", body)
        at = body.get("at")
        if not isinstance(record, dict) or not isinstance(at, str) or not at:
            raise ApiError(
                400,
                'expected {"record": <LanguagePack doc>, "at": <iso8601>}',
            )
        if not self.secret:
            raise ApiError(
                403, "license verification is not configured on this deployment"
            )
        try:
            lic = verify_license(license_token, self.secret, now=at)
            lic = require_feature(lic, Feature.MULTILINGUAL_DECODERS)
        except LicenseError as e:
            raise ApiError(403, str(e)) from e
        try:
            pack = LanguagePack(
                key=str(record["key"]),
                language=str(record["language"]),
                verified_by=str(record["verified_by"]),
                evidence=str(record["evidence"]),
                lexicon=_typed(record["lexicon"], "CommandLexicon"),
            )
        except (KeyError, SchemaError) as e:
            raise ApiError(400, f"invalid LanguagePack doc: {e}") from e
        try:
            lex = install_pack(
                self.engine, pack, lic, at=at, actor=actor
            )
        except LicenseError as e:
            raise ApiError(403, str(e)) from e
        # install_pack emits lexicon.registered + ee.lexicon.installed
        since = len(self.engine.audit) - 2
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_lexicon(lex)
        return {"installed": pack.key, "lexicon_id": lex.id}

    def share_report(
        self, report_id: str, license_token: str, now: str
    ) -> dict[str, Any]:
        if not self.secret:
            raise ApiError(403, "sharing is not configured on this deployment")
        if report_id not in self.engine.reports:
            raise ApiError(404, f"unknown report {report_id}")
        try:
            lic = verify_license(license_token, self.secret, now=now)
            require_feature(lic, Feature.OEM_COMPLIANCE)
        except LicenseError as e:
            raise ApiError(403, str(e)) from e
        token = mint_share_token(
            report_id=report_id, issued_at=now, secret=self.secret
        )
        return {
            "token": token,
            "path": f"/v1/share/{token}",
            "report_id": report_id,
        }

    INQUIRY_WINDOW_S = 600
    INQUIRY_MAX_PER_SOURCE = 8
    EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}$")

    def submit_inquiry(
        self,
        doc: dict[str, Any],
        *,
        actor: str,
        source: str,
    ) -> PartnerInquiry:
        """The public intake (ADR-017) — the marketing surface's one
        unauthenticated write. Server assigns id + timestamp (client
        clocks don't backdate the shared chain), and the audit event
        carries only interest — no PII enters the chain."""
        now = time.monotonic()
        hits = [
            t for t in self._inquiry_hits.get(source, [])
            if now - t < self.INQUIRY_WINDOW_S
        ]
        if len(hits) >= self.INQUIRY_MAX_PER_SOURCE:
            raise ApiError(
                429, "too many inquiries — try again in a few minutes"
            )
        hits.append(now)
        self._inquiry_hits[source] = hits

        email = str(doc.get("email", "")).strip()
        if not self.EMAIL_RE.match(email):
            raise ApiError(400, "email must look like an address")
        try:
            interest = InquiryKind(str(doc.get("interest", "")))
        except ValueError:
            raise ApiError(
                400, "interest must be one of "
                f"{[k.value for k in InquiryKind]}"
            ) from None
        try:
            inquiry = PartnerInquiry(
                id=f"inq-{uuid4().hex[:16]}",
                name=str(doc.get("name", "")).strip(),
                organization=str(doc.get("organization", "")).strip(),
                email=email,
                interest=interest,
                message=str(doc.get("message", "")).strip(),
                created_at=datetime.now(UTC).isoformat(),
            )
        except SchemaError as e:
            raise ApiError(400, f"invalid inquiry: {e}") from e
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=inquiry.created_at,
            actor=actor,
            action="inquiry.received",
            entity_type="PartnerInquiry",
            entity_id=inquiry.id,
            tenant_id="",
            payload={"interest": inquiry.interest.value},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_inquiry(inquiry)
        if self.inquiry_webhook:
            # fire-and-forget: the 201 is already owed; a dead sink
            # must not hold the request lock or the intake hostage
            threading.Thread(
                target=_post_json,
                args=(
                    self.inquiry_webhook,
                    {
                        "type": "inquiry.received",
                        "id": inquiry.id,
                        "name": inquiry.name,
                        "organization": inquiry.organization,
                        "email": inquiry.email,
                        "interest": inquiry.interest.value,
                        "message": inquiry.message,
                        "at": inquiry.created_at,
                    },
                ),
                daemon=True,
            ).start()
        return inquiry

    def revoke_caller_token(
        self, doc: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        """ADR-018: put a caller token's digest on the revocation
        list. The presented token must verify — revoking garbage is
        meaningless and would let anyone plant rows. Idempotent."""
        token = str(doc.get("token", "")).strip()
        if not token:
            raise ApiError(400, "missing token to revoke")
        try:
            payload = inspect_caller_token(token, self.secret or "")
        except AuthError as e:
            raise ApiError(400, f"cannot revoke: {e}") from e
        digest = caller_token_digest(token)
        if self.store.is_token_revoked(digest):
            return {"revoked": digest, "actor": payload["actor"]}
        at = str(doc.get("at", "")) or datetime.now(UTC).isoformat()
        rev = RevokedToken(
            token_sha256=digest,
            actor=str(payload["actor"]),
            revoked_at=at,
            revoked_by=actor,
            reason=str(doc.get("reason", "")),
        )
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=rev.revoked_at, actor=actor,
            action="caller.revoked",
            entity_type="CallerToken", entity_id=digest[:16],
            tenant_id="",
            payload={
                "token_sha256": digest,
                "token_actor": rev.actor,
                "reason": rev.reason,
            },
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_revocation(rev)
        return {"revoked": digest, "actor": rev.actor}

    def audit_verify(self, tenant_id: str | None) -> dict[str, Any]:
        """Partner-facing chain check (ADR-016). Returns the tenant's
        own events verbatim — digest + prev_digest included — so a
        partner can re-walk the hashes client-side and prove their
        slice was not tampered with. The global head is a
        notarizable anchor: pinning it externally binds the entire
        shared chain. The server re-verifies the full chain and
        reports the verdict alongside."""
        events = self.engine.audit
        head = events.head
        return {
            "type": "AuditVerify",
            "verified": events.verify(),
            "chain_length": len(events),
            "genesis": GENESIS_DIGEST,
            "head": (
                {"seq": head.seq, "at": head.at, "digest": head.digest}
                if head
                else None
            ),
            "events": [
                e.body() | {"digest": e.digest}
                for e in events
                if tenant_id is None or e.tenant_id == tenant_id
            ],
        }

    def public_proof(self, token: str) -> dict[str, Any]:
        try:
            report_id = verify_share_token(token, self.secret or "")
        except ShareError as e:
            raise ApiError(403, str(e)) from e
        report = self.engine.reports.get(report_id)
        if report is None:
            raise ApiError(404, f"unknown report {report_id}")
        ev = next(
            (
                e
                for e in self.engine.audit
                if e.entity_id == report_id and e.action == "session.decoded"
            ),
            None,
        )
        attestation = (
            {"action": ev.action, "seq": ev.seq, "digest": ev.digest}
            if ev
            else None
        )
        return proof_of_decode_doc(report, attestation=attestation)

    def record_calibration_round(
        self, body: dict[str, Any], actor: str, license_token: str
    ) -> dict[str, Any]:
        for k in ("session_id", "ordinal", "hypotheses", "expected"):
            if k not in body:
                raise ApiError(400, f"missing field {k}")
        session = self.engine.sessions.get(str(body["session_id"]))
        if session is None:
            raise ApiError(404, f"unknown session {body['session_id']}")
        if not self.secret:
            raise ApiError(
                403, "license verification is not configured on this deployment"
            )
        now = str(body.get("recorded_at", "")) or datetime.now(
            UTC
        ).isoformat()
        try:
            lic = verify_license(license_token, self.secret, now=now)
            require_feature(lic, Feature.CALIBRATED_PROFILES)
        except LicenseError as e:
            raise ApiError(403, str(e)) from e
        hyps, expected = _parse_labeled_round(body)
        try:
            round_ = CalibrationRound(
                index=int(body["ordinal"]),
                hypotheses=tuple(hyps),
                expected=tuple(expected),
            )
        except (SchemaError, TypeError, ValueError) as e:
            raise ApiError(400, f"invalid round: {e}") from e
        # audit-first: a failed write below can't gap the chain
        since = len(self.engine.audit)
        self.engine.audit.append(
            at=now,
            actor=actor,
            action="calibration.round.recorded",
            entity_type="calibration_round",
            entity_id=f"{session.wearer_id}:{round_.index}",
            tenant_id=session.tenant_id,
            payload={"session_id": session.id},
        )
        self.store.append_audit(_new_events(self.engine, since))
        self.store.put_calibration_round(
            session_id=session.id,
            wearer_id=session.wearer_id,
            tenant_id=session.tenant_id,
            round=round_,
            recorded_at=now,
        )
        return {
            "recorded": f"{session.wearer_id}:{round_.index}",
            "session_id": session.id,
        }

    def calibration_report(
        self, wearer_id: str, tag: str, license_token: str, now: str
    ) -> dict[str, Any]:
        if not self.secret:
            raise ApiError(
                403, "license verification is not configured on this deployment"
            )
        try:
            lic = verify_license(license_token, self.secret, now=now)
            require_feature(lic, Feature.CALIBRATED_PROFILES)
        except LicenseError as e:
            raise ApiError(403, str(e)) from e
        result_tag = _enum(ResultTag, tag, "tag")
        rounds = self.store.list_calibration_rounds(wearer_id)
        try:
            rep = calibrate(
                wearer_id, rounds, lic, result_tag=result_tag
            )
        except SchemaError as e:
            raise ApiError(400, str(e)) from e
        return {
            "wearer_id": rep.wearer_id,
            "result_tag": rep.result_tag.value,
            "rounds": [
                {
                    "index": r.index, "n": r.n,
                    "accuracy": r.accuracy,
                    "mean_confidence": r.mean_confidence,
                }
                for r in rep.rounds
            ],
            "accuracy_gain": rep.accuracy_gain,
            "confidence_drift": rep.confidence_drift,
        }


def report_utterances(engine: Engine, report) -> tuple:
    """Utterances evidenced by this report's metrics — the rows decode
    just committed."""
    evidenced: set[str] = set()
    for m in report.metrics:
        evidenced.update(m.evidence)
    return tuple(
        u for u in engine.utterances.values() if u.id in evidenced
    ) or tuple(
        u for u in engine.utterances.values()
        if u.session_id == report.session_id
    )


def _typed(doc: dict[str, Any], type_name: str):
    try:
        obj = from_dict(doc)
    except (SchemaError, KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"invalid {type_name} document: {e}") from e
    if type(obj).__name__ != type_name:
        raise ApiError(
            400, f"expected {type_name} document, got {type(obj).__name__}"
        )
    return obj


def _parse_labeled_round(body: dict[str, Any]):
    """Parse a calibration round's hypotheses + expected labels."""
    hyps_raw, exp_raw = body["hypotheses"], body["expected"]
    if not isinstance(hyps_raw, list) or not isinstance(exp_raw, list):
        raise ApiError(400, "hypotheses and expected must be lists")
    hyps: list[DecodeHypothesis] = []
    for i, h in enumerate(hyps_raw):
        if not isinstance(h, dict):
            raise ApiError(400, f"hypotheses[{i}] must be an object")
        try:
            hyps.append(DecodeHypothesis(
                window_start_ms=int(h["window_start_ms"]),
                window_end_ms=int(h["window_end_ms"]),
                transcript=str(h["transcript"]),
                confidence=float(h["confidence"]),
            ))
        except (KeyError, TypeError, ValueError) as e:
            raise ApiError(400, f"hypotheses[{i}] invalid: {e}") from e
    expected: list[CommandKind | None] = []
    for i, kind in enumerate(exp_raw):
        if kind is None:
            expected.append(None)
            continue
        try:
            expected.append(CommandKind(str(kind)))
        except ValueError:
            raise ApiError(400, f"expected[{i}] invalid kind {kind!r}") from None
    return hyps, expected


def _enum(tp: type, value: str, name: str):
    try:
        return tp(value)
    except ValueError as e:
        raise ApiError(400, f"invalid {name} {value!r}") from e


def _admin_only(caller: Caller | None) -> None:
    """Admin-scope gate — tenant rosters and platform assets
    (lexicons, /ee packs) are cross-tenant surfaces."""
    if caller is not None and not caller.is_admin():
        raise ApiError(403, "requires admin scope")


def _scoped(caller: Caller | None, tenant_id: str) -> None:
    """Caller-declared tenant must cover the tenant named in a
    request body or query. 403: the caller asserted a tenant it
    cannot act on."""
    if caller is not None and not caller.sees(tenant_id):
        raise ApiError(
            403, f"caller is not scoped to tenant {tenant_id!r}"
        )


def _tenant_filter(caller: Caller | None, rows) -> list:
    """List-endpoint view: admin sees all, operator sees its tenant."""
    return [r for r in rows if caller is None or caller.sees(r.tenant_id)]


def _resource_scoped(caller: Caller | None, tenant_id: str) -> None:
    """Id-addressed resources hide rather than refuse cross-tenant
    access — a 403 would reveal the row exists."""
    if caller is not None and not caller.sees(tenant_id):
        raise ApiError(404, "not found")


def _routes(
    app: _App,
    method: str,
    path: str,
    query: dict[str, list[str]],
    body: dict[str, Any] | None,
    actor: str,
    license_token: str,
    caller: Caller | None,
    source: str,
):
    if method == "GET" and path == "/healthz":
        head = app.engine.audit.head
        return 200, {"ok": True, "audit_head": head.digest if head else None}
    if method == "GET" and path == "/v1/tenants":
        _admin_only(caller)
        return 200, {
            "tenants": [to_dict(t) for t in app.store.list_tenants()]
        }
    if method == "GET" and path == "/v1/wearers":
        tenant = (query.get("tenant") or [""])[0] or None
        if caller is not None and caller.tenant_id is not None:
            tenant = caller.tenant_id
        return 200, {
            "wearers": [to_dict(w) for w in app.store.list_wearers(tenant)]
        }
    if method == "GET" and path == "/v1/devices":
        return 200, {
            "devices": [
                to_dict(d)
                for d in _tenant_filter(caller, app.engine.devices.values())
            ]
        }
    if method == "GET" and path == "/v1/lexicons":
        # platform assets — visible to every authenticated caller
        return 200, {
            "lexicons": [to_dict(lx) for lx in app.engine.lexicons.values()]
        }
    if method == "GET" and path == "/v1/sessions":
        return 200, {
            "sessions": [
                to_dict(s)
                for s in _tenant_filter(caller, app.engine.sessions.values())
            ]
        }
    if method == "GET" and path.startswith("/v1/sessions/"):
        sid = path.rsplit("/", 1)[-1]
        s = app.engine.sessions.get(sid)
        if s is None:
            raise ApiError(404, f"unknown session {sid}")
        _resource_scoped(caller, s.tenant_id)
        return 200, to_dict(s)
    if method == "GET" and path == "/v1/reports":
        return 200, {
            "reports": [
                to_dict(r)
                for r in _tenant_filter(caller, app.engine.reports.values())
            ]
        }
    if method == "GET" and path.startswith("/v1/reports/"):
        rid = path.rsplit("/", 1)[-1]
        r = app.engine.reports.get(rid)
        if r is None:
            raise ApiError(404, f"unknown report {rid}")
        _resource_scoped(caller, r.tenant_id)
        return 200, to_dict(r)
    if method == "GET" and path == "/v1/export":
        # portability surface: operators are pinned to their tenant,
        # admins must name one
        tenant = (query.get("tenant") or [""])[0] or None
        if caller is not None and caller.tenant_id is not None:
            tenant = caller.tenant_id
        if not tenant:
            raise ApiError(400, "export requires ?tenant=<id>")
        _scoped(caller, tenant)
        return 200, app.export_tenant_state(
            tenant, actor, datetime.now(UTC).isoformat()
        )
    if method == "DELETE" and path.startswith("/v1/tenants/"):
        tid = path.rsplit("/", 1)[-1]
        _admin_only(caller)
        return 200, app.offboard_tenant(
            tid, actor, datetime.now(UTC).isoformat()
        )
    if method == "DELETE" and path.startswith("/v1/wearers/"):
        wid = path.rsplit("/", 1)[-1]
        w = app.store.get_wearer(wid)
        if w is not None:
            _resource_scoped(caller, w.tenant_id)
        return 200, app.erase_wearer(
            wid, actor, datetime.now(UTC).isoformat()
        )
    if method == "DELETE" and path.startswith("/v1/inquiries/"):
        qid = path.rsplit("/", 1)[-1]
        _admin_only(caller)
        return 200, app.erase_inquiry(
            qid, actor, datetime.now(UTC).isoformat()
        )
    if method == "GET" and path == "/v1/audit":
        # operators always see their own slice; admin picks via
        # ?tenant= or notarizes the whole chain
        tenant = (query.get("tenant") or [""])[0] or None
        if caller is not None and caller.tenant_id is not None:
            tenant = caller.tenant_id
        return 200, app.audit_verify(tenant)
    if method == "POST" and path == "/v1/inquiries":
        assert body is not None
        q = app.submit_inquiry(body, actor="public:web", source=source)
        _bump(app, "inquiries.received")
        return 201, {"id": q.id, "at": q.created_at}
    if method == "GET" and path == "/v1/inquiries":
        _admin_only(caller)
        return 200, {
            "inquiries": [to_dict(q) for q in app.store.list_inquiries()]
        }
    if method == "GET" and path == "/v1/metrics":
        _admin_only(caller)
        return 200, {
            "uptime_s": round(time.time() - app.started_at, 3),
            "counters": dict(sorted(app.metrics.items())),
        }
    if method == "GET" and path == "/v1/auth/revocations":
        _admin_only(caller)
        return 200, {
            "revocations": [
                {
                    "token_sha256": r.token_sha256,
                    "actor": r.actor,
                    "revoked_at": r.revoked_at,
                    "revoked_by": r.revoked_by,
                    "reason": r.reason,
                }
                for r in app.store.list_revocations()
            ]
        }
    if method == "POST" and path == "/v1/auth/revocations":
        assert body is not None
        _admin_only(caller)
        _bump(app, "auth.revocations")
        return 201, app.revoke_caller_token(body, actor)
    if method == "POST" and path.endswith("/share") and path.startswith(
        "/v1/reports/"
    ):
        assert body is not None
        rid = path.split("/")[3]
        r = app.engine.reports.get(rid)
        if r is not None:
            _resource_scoped(caller, r.tenant_id)
        token_in = str(body.get("license", "")) or license_token
        if not token_in:
            raise ApiError(400, "missing license token")
        now = str(body.get("now", "")) or datetime.now(UTC).isoformat()
        return 201, app.share_report(rid, token_in, now)
    if method == "GET" and path.startswith("/v1/share/"):
        return 200, app.public_proof(path.rsplit("/", 1)[-1])
    if method == "GET" and path == "/v1/calibration":
        wearer = (query.get("wearer") or [""])[0]
        tag = (query.get("tag") or [""])[0]
        if not wearer or not tag:
            raise ApiError(400, "calibration requires wearer + tag params")
        w = app.store.get_wearer(wearer)
        if w is not None:
            _resource_scoped(caller, w.tenant_id)
        now = (query.get("now") or [""])[0] or datetime.now(
            UTC
        ).isoformat()
        return 200, app.calibration_report(
            wearer, tag, license_token, now
        )
    if method == "POST" and path in (
        "/v1/devices", "/v1/lexicons", "/v1/tenants", "/v1/wearers",
    ):
        assert body is not None
        record = body.get("record", body)
        at = body.get("at")
        if not isinstance(record, dict) or not isinstance(at, str) or not at:
            raise ApiError(
                400, 'expected {"record": <record doc>, "at": <iso8601>}'
            )
        if path in ("/v1/tenants", "/v1/lexicons"):
            # tenant roster + platform assets are admin surfaces
            _admin_only(caller)
        else:
            _scoped(caller, str(record.get("tenant_id", "")))
        if path in ("/v1/tenants", "/v1/wearers"):
            kind = "Tenant" if path == "/v1/tenants" else "Wearer"
            return 201, to_dict(app._provision(kind, record, at, actor))
        kind = "Device" if path == "/v1/devices" else "CommandLexicon"
        return 201, to_dict(app._write_record(kind, record, at, actor))
    if method == "POST" and path == "/v1/sessions":
        assert body is not None
        _scoped(caller, str(body.get("tenant_id", "")))
        _bump(app, "sessions.opened")
        return 201, to_dict(app.open_session(body, actor))
    if method == "POST" and path.endswith("/close") \
            and path.startswith("/v1/sessions/"):
        assert body is not None
        sid = path.split("/")[3]
        s = app.engine.sessions.get(sid)
        if s is not None:
            _resource_scoped(caller, s.tenant_id)
        return 200, to_dict(app.close_session(sid, body, actor))
    if method == "POST" and path.endswith("/decode") \
            and path.startswith("/v1/sessions/"):
        assert body is not None
        sid = path.split("/")[3]
        s = app.engine.sessions.get(sid)
        if s is not None:
            _resource_scoped(caller, s.tenant_id)
        _bump(app, "sessions.decoded")
        return 201, to_dict(app.decode(sid, body, actor))
    if method == "POST" and path == "/v1/packs/install":
        assert body is not None
        _admin_only(caller)
        return 201, app.install_pack(body, actor, license_token)
    if method == "POST" and path == "/v1/calibration/rounds":
        assert body is not None
        s = app.engine.sessions.get(str(body.get("session_id", "")))
        if s is not None:
            _resource_scoped(caller, s.tenant_id)
        token_in = str(body.get("license", "")) or license_token
        if not token_in:
            raise ApiError(400, "missing license token")
        return 201, app.record_calibration_round(body, actor, token_in)
    raise ApiError(404, f"{method} {path}")


def make_handler(app: _App):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _reply(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            with app.lock:
                _bump(app, "requests.total")
                _bump(app, f"requests.{self.command.lower()}")
                _bump(app, f"responses.{status // 100}xx")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _dispatch(self, method: str) -> None:
            actor = self.headers.get("X-Actor", "api:anonymous")
            license_token = self.headers.get("X-License", "")
            path, _, qs = self.path.partition("?")
            query = parse_qs(qs)
            # auth gate: /healthz is liveness, /v1/share/{token} is the
            # public proof surface — everything else needs a caller
            # token once auth is required. The token, not X-Actor, is
            # then the audit actor source.
            caller: Caller | None = None
            public = path == "/healthz" or (
                method == "GET" and path.startswith("/v1/share/")
            ) or (method == "POST" and path == "/v1/inquiries")
            if app.auth_required and not public:
                scheme, _, cred = self.headers.get(
                    "Authorization", ""
                ).partition(" ")
                if scheme.lower() != "bearer" or not cred:
                    self._reply(401, {"error": "missing bearer token"})
                    return
                try:
                    caller = verify_caller_token(cred, app.secret or "")
                except AuthError as e:
                    self._reply(401, {"error": str(e)})
                    return
                if app.store.is_token_revoked(caller_token_digest(cred)):
                    self._reply(
                        401, {"error": "caller token revoked"}
                    )
                    return
                actor = caller.actor
            body: dict[str, Any] | None = None
            try:
                if method == "POST":
                    n = int(self.headers.get("Content-Length", 0))
                    raw = self.rfile.read(n) if n else b"{}"
                    body = json.loads(raw.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ApiError(400, "request body must be a JSON object")
                with app.lock:
                    status, payload = _routes(
                        app, method, path, query, body, actor,
                        license_token, caller, self.client_address[0],
                    )
            except json.JSONDecodeError as e:
                status, payload = 400, {"error": f"bad JSON: {e}"}
            except ApiError as e:
                status, payload = e.status, {"error": str(e)}
            except EngineError as e:
                status, payload = 409, {"error": str(e)}
            # request boundary: store failures (FK, conn) must map to a
            # JSON 500, never a dropped connection
            except Exception as e:  # noqa: BLE001
                status, payload = 500, {"error": f"internal: {e}"}
            self._reply(status, payload)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def do_DELETE(self) -> None:
            self._dispatch("DELETE")

        def log_message(self, fmt: str, *args: Any) -> None:
            pass

    return Handler


# Binds that expose the service beyond loopback. With auth off, every
# route — provisioning, decode, audit, offboard — would be open to the
# network, so the entrypoints refuse unless the operator opts in.
_EXPOSED_BINDS = {"", "0.0.0.0", "::", "::0", "0:0:0:0:0:0:0:0"}


def guard_bind_safety(
    host: str, *, auth_required: bool, allow_open: bool
) -> None:
    """Fail closed on a non-loopback bind with auth disabled."""
    if (
        auth_required
        or allow_open
        or host.strip().lower() not in _EXPOSED_BINDS
    ):
        return
    raise SystemExit(
        f"refusing to bind {host!r} with auth disabled — the full route "
        "table would be unauthenticated. Set SUBVOCAL_API_AUTH=required "
        "(or --require-auth), or pass --allow-open / "
        "SUBVOCAL_ALLOW_OPEN=1 to acknowledge an open deployment."
    )


def create_server(
    store: Store | None = None,
    host: str = "127.0.0.1",
    port: int = 8321,
    secret: str | None = None,
    auth_required: bool = False,
    inquiry_webhook: str | None = None,
) -> ThreadingHTTPServer:
    app = _App(
        store or MemoryStore(), secret=secret,
        auth_required=auth_required, inquiry_webhook=inquiry_webhook,
    )
    return ThreadingHTTPServer((host, port), make_handler(app))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="subvocal API (memory store)"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8321)
    parser.add_argument(
        "--secret",
        default=os.environ.get("SUBVOCAL_API_SECRET"),
        help="signing secret for license + caller tokens "
        "(env: SUBVOCAL_API_SECRET)",
    )
    parser.add_argument(
        "--require-auth",
        action="store_true",
        default=os.environ.get("SUBVOCAL_API_AUTH") == "required",
        help="require Authorization: Bearer caller tokens "
        "(env: SUBVOCAL_API_AUTH=required)",
    )
    parser.add_argument(
        "--allow-open",
        action="store_true",
        default=os.environ.get("SUBVOCAL_ALLOW_OPEN") == "1",
        help="permit a non-loopback bind with auth disabled "
        "(env: SUBVOCAL_ALLOW_OPEN=1)",
    )
    args = parser.parse_args()
    guard_bind_safety(
        args.host,
        auth_required=args.require_auth,
        allow_open=args.allow_open,
    )
    httpd = create_server(
        host=args.host,
        port=args.port,
        secret=args.secret,
        auth_required=args.require_auth,
    )
    print(f"subvocal api listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
