"""Caller-token revocation tests (ADR-018): POST /v1/auth/revocations
is admin-only, digests (not tokens) are what the store holds, a
revoked token fails auth at request time, and the chain records
caller.revoked. Includes the inquiry-webhook sink boundary."""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from srv.api import create_server
from srv.auth import caller_token_digest, mint_caller_token
from srv.store import MemoryStore

SECRET = "-".join(("revocation", "test", "secret"))  # noqa: FLY002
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


class TestRevocation(unittest.TestCase):
    """Digest-keyed revocation, enforced at request time."""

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

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def test_revoked_token_gets_401(self):
        op = mint("ops:one", "operator", "t-1")
        st, _ = _req(self.base, "GET", "/v1/lexicons", token=op)
        self.assertEqual(st, 200)
        st, doc = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": op}, token=self.admin,
        )
        self.assertEqual(st, 201)
        self.assertEqual(doc["actor"], "ops:one")
        st, doc = _req(self.base, "GET", "/v1/lexicons", token=op)
        self.assertEqual(st, 401)
        self.assertIn("revoked", doc["error"])

    def test_revoke_is_admin_only(self):
        op = mint("ops:two", "operator", "t-1")
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": op}, token=op,
        )
        self.assertEqual(st, 403)
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations", {"token": op}
        )
        self.assertEqual(st, 401)
        st, _ = _req(self.base, "GET", "/v1/auth/revocations", token=op)
        self.assertEqual(st, 403)

    def test_garbage_token_rejected(self):
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": "not-a-token"}, token=self.admin,
        )
        self.assertEqual(st, 400)
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": ""}, token=self.admin,
        )
        self.assertEqual(st, 400)

    def test_revoke_is_idempotent_and_lists(self):
        op = mint("ops:three", "operator", "t-1")
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": op, "reason": "device lost"}, token=self.admin,
        )
        self.assertEqual(st, 201)
        st, _ = _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": op}, token=self.admin,
        )
        self.assertEqual(st, 201)  # same digest — idempotent
        st, doc = _req(
            self.base, "GET", "/v1/auth/revocations", token=self.admin
        )
        self.assertEqual(st, 200)
        digest = caller_token_digest(op)
        rows = [r for r in doc["revocations"]
                if r["token_sha256"] == digest]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["actor"], "ops:three")
        self.assertEqual(rows[0]["reason"], "device lost")

    def test_audit_records_revocation_without_token_material(self):
        op = mint("ops:four", "operator", "t-1")
        _req(
            self.base, "POST", "/v1/auth/revocations",
            {"token": op, "reason": "rotation"}, token=self.admin,
        )
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertEqual(st, 200)
        events = [e for e in doc["events"]
                  if e["action"] == "caller.revoked"]
        self.assertTrue(events)
        last = events[-1]
        self.assertEqual(last["payload"]["token_actor"], "ops:four")
        # the chain carries the digest, never the token itself
        self.assertNotIn(op, json.dumps(last))


class TestInquiryWebhook(unittest.TestCase):
    """SUBVOCAL_INQUIRY_WEBHOOK sink: the intake POSTs the inquiry to a
    configured URL on a daemon thread — failure never blocks the 201."""

    def _receiver(self) -> tuple[ThreadingHTTPServer, list[dict]]:
        captured: list[dict] = []

        class Receiver(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                n = int(self.headers.get("Content-Length", 0))
                captured.append(json.loads(self.rfile.read(n)))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a) -> None:
                pass

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
        threading.Thread(
            target=httpd.serve_forever, daemon=True
        ).start()
        return httpd, captured

    def test_inquiry_fires_webhook(self):
        sink, captured = self._receiver()
        try:
            server = create_server(
                MemoryStore(), port=0, secret=SECRET,
                inquiry_webhook=(
                    f"http://127.0.0.1:{sink.server_port}/hook"
                ),
            )
            t = threading.Thread(
                target=server.serve_forever, daemon=True
            )
            t.start()
            base = f"http://127.0.0.1:{server.server_port}"
            st, _ = _req(
                base, "POST", "/v1/inquiries",
                {
                    "name": "Webhook Watcher",
                    "organization": "Acme",
                    "email": "watcher@acme.example",
                    "interest": "pilot",
                    "message": "watch the wire",
                },
            )
            self.assertEqual(st, 201)
            for _ in range(50):  # daemon thread — allow up to 5s
                if captured:
                    break
                threading.Event().wait(0.1)
            server.shutdown()
            t.join()
        finally:
            sink.shutdown()
        self.assertEqual(len(captured), 1)
        doc = captured[0]
        self.assertEqual(doc["type"], "inquiry.received")
        self.assertEqual(doc["name"], "Webhook Watcher")
        self.assertEqual(doc["interest"], "pilot")
        self.assertTrue(doc["id"].startswith("inq-"))

    def test_dead_webhook_still_serves_201(self):
        server = create_server(
            MemoryStore(), port=0, secret=SECRET,
            inquiry_webhook="http://127.0.0.1:1/dead",
        )
        t = threading.Thread(
            target=server.serve_forever, daemon=True
        )
        t.start()
        base = f"http://127.0.0.1:{server.server_port}"
        st, doc = _req(
            base, "POST", "/v1/inquiries",
            {
                "name": "Resilient",
                "organization": "",
                "email": "r@acme.example",
                "interest": "other",
                "message": "sink is dead",
            },
        )
        server.shutdown()
        t.join()
        self.assertEqual(st, 201)
        self.assertTrue(doc["id"].startswith("inq-"))


if __name__ == "__main__":
    unittest.main()
