"""Public inquiry intake tests (ADR-017): POST /v1/inquiries is the
one unauthenticated write surface — server-assigned id/timestamp,
PII stays out of the audit chain, per-source rate limit, admin-only
read."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from srv.api import create_server
from srv.auth import mint_caller_token
from srv.store import MemoryStore

SECRET = "-".join(("inquiry", "test", "secret"))  # noqa: FLY002
T = "2026-12-26T10:00:00Z"
EXP = "2030-01-01T00:00:00Z"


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


def mint(actor: str, role: str, tenant: str | None = None) -> str:
    return mint_caller_token(
        actor=actor, tenant_id=tenant, role=role,
        issued_at=T, expires_at=EXP, secret=SECRET,
    )


def inquiry_body(**kw) -> dict:
    doc = {
        "name": "Mara Ilyen",
        "organization": "Northside Fabrication",
        "email": "mara@northside.example",
        "interest": "pilot",
        "message": "We want to run a 4-patch factory floor pilot in Q1.",
    }
    doc.update(kw)
    return doc


class TestInquiryPublic(unittest.TestCase):
    """POST /v1/inquiries works with no caller at all — in auth-required
    mode too — while the read side stays admin-only."""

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
        cls.op = mint("ops:one", "operator", "t-1")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def test_submit_without_token(self):
        st, doc = _req(self.base, "POST", "/v1/inquiries", inquiry_body())
        self.assertEqual(st, 201)
        self.assertTrue(doc["id"].startswith("inq-"))
        self.assertIn("at", doc)

    def test_read_requires_admin(self):
        _req(self.base, "POST", "/v1/inquiries",
             inquiry_body(name="Second"))
        st, _ = _req(self.base, "GET", "/v1/inquiries")
        self.assertEqual(st, 401)
        st, _ = _req(self.base, "GET", "/v1/inquiries", token=self.op)
        self.assertEqual(st, 403)
        st, doc = _req(self.base, "GET", "/v1/inquiries", token=self.admin)
        self.assertEqual(st, 200)
        names = [q["name"] for q in doc["inquiries"]]
        self.assertIn("Mara Ilyen", names)
        self.assertIn("Second", names)

    def test_validation(self):
        st, _ = _req(self.base, "POST", "/v1/inquiries",
                     inquiry_body(email="not-an-address"))
        self.assertEqual(st, 400)
        st, _ = _req(self.base, "POST", "/v1/inquiries",
                     inquiry_body(name=""))
        self.assertEqual(st, 400)
        st, _ = _req(self.base, "POST", "/v1/inquiries",
                     inquiry_body(interest="spam"))
        self.assertEqual(st, 400)
        st, _ = _req(self.base, "POST", "/v1/inquiries",
                     inquiry_body(message="x" * 6000))
        self.assertEqual(st, 400)

    def test_audit_records_event_without_pii(self):
        st, _ = _req(self.base, "POST", "/v1/inquiries", inquiry_body())
        self.assertEqual(st, 201)
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertEqual(st, 200)
        events = [
            e for e in doc["events"] if e["action"] == "inquiry.received"
        ]
        self.assertTrue(events)
        ev = events[-1]
        self.assertEqual(ev["actor"], "public:web")
        self.assertEqual(ev["tenant_id"], "")
        blob = json.dumps(ev)
        self.assertNotIn("northside.example", blob)
        self.assertNotIn("Mara", blob)


class TestInquiryRateLimit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(MemoryStore(), port=0, secret=SECRET)
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def test_sliding_window(self):
        # all requests share 127.0.0.1 as source → limit applies
        codes = []
        for i in range(9):
            st, _ = _req(self.base, "POST", "/v1/inquiries",
                         inquiry_body(message=f"msg {i}"))
            codes.append(st)
        self.assertEqual(codes[:8], [201] * 8)
        self.assertEqual(codes[8], 429)


if __name__ == "__main__":
    unittest.main()
