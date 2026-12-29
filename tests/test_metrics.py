"""GET /v1/metrics: admin-gated in-process counters — the surface a
monitoring sink scrapes. Requests, per-method, status-class and
domain counters; auth failures are counted too."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from srv.api import create_server
from srv.auth import mint_caller_token
from srv.store import MemoryStore

SECRET = "-".join(("metrics", "test", "secret"))  # noqa: FLY002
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


class TestMetrics(unittest.TestCase):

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
        cls.admin = mint("ops:metrics", "admin")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def test_metrics_requires_admin(self):
        op = mint("ops:notadmin", "operator", "t-1")
        st, _ = _req(self.base, "GET", "/v1/metrics", token=op)
        self.assertEqual(st, 403)
        st, _ = _req(self.base, "GET", "/v1/metrics")
        self.assertEqual(st, 401)

    def test_counters_reflect_traffic(self):
        # baseline read, then traffic, then re-read — self-contained
        # (the in-flight /v1/metrics call counts after it returns)
        st, doc = _req(self.base, "GET", "/v1/metrics", token=self.admin)
        self.assertEqual(st, 200)
        self.assertIn("uptime_s", doc)
        base_total = doc["counters"].get("requests.total", 0)
        _req(self.base, "GET", "/v1/metrics", token=self.admin)
        _req(self.base, "GET", "/v1/metrics")  # unauthenticated → 401
        st, doc = _req(self.base, "GET", "/v1/metrics", token=self.admin)
        c = doc["counters"]
        self.assertEqual(c["requests.total"], base_total + 3)
        self.assertGreaterEqual(c["requests.get"], 3)
        self.assertGreaterEqual(c["responses.4xx"], 1)  # the 401
        self.assertGreaterEqual(c["responses.2xx"], 1)

    def test_domain_counters(self):
        st, _ = _req(
            self.base, "POST", "/v1/inquiries",
            {
                "name": "Metric Minder",
                "organization": "Acme",
                "email": "m@acme.example",
                "interest": "pilot",
                "message": "count me",
            },
        )
        self.assertEqual(st, 201)
        st, doc = _req(self.base, "GET", "/v1/metrics", token=self.admin)
        self.assertEqual(st, 200)
        self.assertEqual(doc["counters"]["inquiries.received"], 1)


if __name__ == "__main__":
    unittest.main()
