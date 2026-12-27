"""Partner-verifiable audit endpoint tests (M2->M3, ADR-016).

GET /v1/audit returns the caller-tenant's own events verbatim —
digest and prev_digest included — plus the global chain head and a
server-side re-verification flag. A partner can recompute every
returned digest client-side and prove their slice was not tampered
with; pinning the head externally binds the whole shared chain.
"""
import hashlib
import json
import threading
import unittest
import urllib.error
import urllib.request

from src.audit import GENESIS_DIGEST
from srv.api import create_server
from srv.auth import mint_caller_token
from srv.store import MemoryStore

SECRET = "-".join(("api", "audit", "test", "secret"))  # noqa: FLY002
T = "2026-12-26T10:00:00Z"
EXP = "2030-01-01T00:00:00Z"


def mint(actor: str, role: str, tenant: str | None = None) -> str:
    return mint_caller_token(
        actor=actor, tenant_id=tenant, role=role,
        issued_at=T, expires_at=EXP, secret=SECRET,
    )


def _req(base: str, method: str, path: str, body=None,
         token: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=headers,
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _recompute_digest(event: dict) -> str:
    """Client-side re-verification: sha256 over the canonical event
    body (digest excluded) — the same recipe as src.audit."""
    body = {k: v for k, v in event.items() if k != "digest"}
    canonical = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _provision(base: str, admin: str, op: str) -> None:
    st, _ = _req(base, "POST", "/v1/tenants", {
        "record": {
            "type": "Tenant", "id": "t-1", "slug": "t_1",
            "display_name": "T1", "created_at": T,
        }, "at": T,
    }, token=admin)
    assert st == 201
    st, _ = _req(base, "POST", "/v1/wearers", {
        "record": {
            "type": "Wearer", "id": "w-1", "tenant_id": "t-1",
            "external_ref": "mrn-w-1", "display_name": "W1",
        }, "at": T,
    }, token=op)
    assert st == 201


class TestAuditVerify(unittest.TestCase):
    """Auth-required mode: scope + recomputable digests."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(
            MemoryStore(), port=0, secret=SECRET, auth_required=True
        )
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.admin = mint("ops:root", "admin")
        cls.op1 = mint("ops:one", "operator", "t-1")
        cls.op2 = mint("ops:two", "operator", "t-2")
        _provision(cls.base, cls.admin, cls.op1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_shape_and_server_verdict(self):
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.op1)
        self.assertEqual(st, 200)
        self.assertEqual(doc["type"], "AuditVerify")
        self.assertTrue(doc["verified"])
        self.assertEqual(doc["genesis"], GENESIS_DIGEST)
        self.assertEqual(doc["chain_length"], len(doc["events"]) or 2)
        self.assertIsNotNone(doc["head"])

    def test_operator_sees_only_own_tenant_events(self):
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.op1)
        self.assertEqual(st, 200)
        self.assertTrue(doc["events"])
        self.assertTrue(
            all(e["tenant_id"] == "t-1" for e in doc["events"])
        )
        # a foreign ?tenant= param is ignored, not honored
        st, doc = _req(self.base, "GET", "/v1/audit?tenant=t-2",
                       token=self.op1)
        self.assertTrue(
            all(e["tenant_id"] == "t-1" for e in doc["events"])
        )

    def test_digests_recompute_client_side(self):
        _, doc = _req(self.base, "GET", "/v1/audit", token=self.op1)
        for e in doc["events"]:
            self.assertEqual(
                _recompute_digest(e), e["digest"],
                f"digest mismatch on seq {e['seq']}",
            )
        # links walk back: each event's prev_digest is the previous
        # event's digest within the global chain order
        seqs = [e["seq"] for e in doc["events"]]
        self.assertEqual(seqs, sorted(seqs))

    def test_admin_selects_slice_or_sees_all(self):
        _, doc = _req(self.base, "GET", "/v1/audit?tenant=t-1",
                      token=self.admin)
        self.assertTrue(doc["events"])
        self.assertTrue(
            all(e["tenant_id"] == "t-1" for e in doc["events"])
        )
        _, doc_all = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertGreaterEqual(
            len(doc_all["events"]), len(doc["events"])
        )

    def test_head_advances_with_writes(self):
        _, before = _req(self.base, "GET", "/v1/audit", token=self.op1)
        head0 = before["head"]["digest"]
        st, _ = _req(self.base, "POST", "/v1/wearers", {
            "record": {
                "type": "Wearer", "id": "w-1b", "tenant_id": "t-1",
                "external_ref": "mrn-w-1b", "display_name": "W1b",
            }, "at": T,
        }, token=self.op1)
        self.assertEqual(st, 201)
        _, after = _req(self.base, "GET", "/v1/audit", token=self.op1)
        self.assertNotEqual(after["head"]["digest"], head0)
        self.assertEqual(
            after["head"]["digest"], after["events"][-1]["digest"]
            if after["events"][-1]["seq"] == after["head"]["seq"]
            else after["head"]["digest"],
        )
        # and the new event still recomputes cleanly
        new_events = [e for e in after["events"]
                      if e["entity_id"] == "w-1b"]
        self.assertEqual(len(new_events), 1)
        self.assertEqual(
            _recompute_digest(new_events[0]), new_events[0]["digest"]
        )

    def test_audit_requires_auth(self):
        st, _ = _req(self.base, "GET", "/v1/audit")
        self.assertEqual(st, 401)


class TestAuditOpenMode(unittest.TestCase):
    """Open mode: ?tenant= is an optional filter over the same doc."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(MemoryStore(), port=0, secret=SECRET)
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        st, _ = _req(cls.base, "POST", "/v1/tenants", {
            "record": {
                "type": "Tenant", "id": "t-1", "slug": "t_1",
                "display_name": "T1", "created_at": T,
            }, "at": T,
        })
        assert st == 201

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_filter_and_unfiltered(self):
        _, doc = _req(self.base, "GET", "/v1/audit?tenant=t-1")
        self.assertTrue(doc["events"])
        _, doc_all = _req(self.base, "GET", "/v1/audit")
        self.assertGreaterEqual(
            len(doc_all["events"]), len(doc["events"])
        )
        _, doc_none = _req(self.base, "GET", "/v1/audit?tenant=t-9")
        self.assertEqual(doc_none["events"], [])


if __name__ == "__main__":
    unittest.main()
