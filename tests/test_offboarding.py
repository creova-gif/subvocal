"""Offboarding, erasure and export routes — the lifecycle-end surface.

DELETE /v1/tenants/{id} (admin) cascades all tenant content but keeps
the audit chain; DELETE /v1/wearers/{id} (tenant-scoped) is the
data-subject erasure path; DELETE /v1/inquiries/{id} (admin) erases
intake PII; GET /v1/export?tenant= emits the checksummed bundle."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from benchmarks.corpus import baseline_lexicon, factory_channels
from src.export import ExportBundle, verify_bundle
from src.schemas import to_dict
from srv.api import create_server
from srv.auth import mint_caller_token
from srv.store import MemoryStore

SECRET = "-".join(("offboard", "test", "secret"))  # noqa: FLY002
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


class TestOffboarding(unittest.TestCase):
    """Admin tenant dissolution + wearer/inquiry erasure."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.store = MemoryStore()
        cls.server = create_server(
            cls.store, port=0, secret=SECRET, auth_required=True
        )
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.admin = mint("ops:admin", "admin")
        cls.op1 = mint("ops:t1", "operator", "t-1")
        cls.op2 = mint("ops:t2", "operator", "t-2")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def _provision(self, tid: str, wid: str, token: str) -> None:
        st, _ = _req(self.base, "POST", "/v1/tenants", {
            "record": {
                "type": "Tenant", "id": tid, "slug": tid.replace("-", "_"),
                "display_name": tid, "created_at": T,
            }, "at": T}, token=self.admin)
        assert st == 201
        st, _ = _req(self.base, "POST", "/v1/wearers", {
            "record": {
                "type": "Wearer", "id": wid, "tenant_id": tid,
                "external_ref": f"mrn-{wid}", "display_name": wid,
            }, "at": T}, token=token)
        assert st == 201

    def _capture_loop(self, tid: str, wid: str, did: str,
                      token: str) -> None:
        _req(self.base, "POST", "/v1/devices", {
            "record": {
                "type": "Device", "id": did, "tenant_id": tid,
                "serial": f"SV-{did}", "hardware_rev": "1.0",
                "firmware_version": "1.0", "site_label": "line-3",
                "enrolled_at": T,
            }, "at": T}, token=token)
        _req(self.base, "POST", "/v1/lexicons", {
            "record": to_dict(baseline_lexicon()), "at": T},
            token=self.admin)
        st, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": tid, "device_id": did, "wearer_id": wid,
            "environment": "factory",
            "channels": [
                {"site": c.site.value, "gain": c.gain,
                 "sample_rate_hz": c.sample_rate_hz}
                for c in factory_channels()
            ],
            "started_at": "2026-12-26T10:05:00Z",
        }, token=token)
        assert st == 201, sess
        sid = sess["id"]
        _req(self.base, "POST", f"/v1/sessions/{sid}/close", {
            "signal_refs": [{
                "window": {"start_ms": 0, "end_ms": 4200},
                "signal_hash": "d" * 64,
                "channel_count": len(list(factory_channels())),
            }],
            "ended_at": "2026-12-26T10:10:00Z",
        }, token=token)
        st, rep = _req(self.base, "POST", f"/v1/sessions/{sid}/decode", {
            "decoder_profile": "baseline_en_commands",
            "model_version": "baseline-en-0.1.0",
            "lexicon_id": baseline_lexicon().id,
            "hypotheses": [
                {"window_start_ms": 0, "window_end_ms": 1400,
                 "transcript": "acknowledge alert", "confidence": 0.9},
            ],
            "created_at": "2026-12-26T10:12:00Z",
            "result_tag": "pilot",
        }, token=token)
        assert st == 201, rep

    def test_tenant_offboard_cascades_and_keeps_chain(self):
        self._provision("t-1", "w-1", self.op1)
        self._capture_loop("t-1", "w-1", "d-1", self.op1)
        st, doc = _req(
            self.base, "DELETE", "/v1/tenants/t-1", token=self.admin
        )
        self.assertEqual(st, 200, doc)
        self.assertEqual(doc["offboarded"], "t-1")
        r = doc["removed"]
        self.assertEqual(r["tenants"], 1)
        self.assertEqual(r["wearers"], 1)
        self.assertEqual(r["devices"], 1)
        self.assertEqual(r["sessions"], 1)
        self.assertEqual(r["reports"], 1)
        self.assertGreaterEqual(r.get("signal_refs", 0), 1)
        # engine state evicted — nothing of t-1 remains visible
        st, doc = _req(self.base, "GET", "/v1/sessions", token=self.admin)
        self.assertEqual(doc["sessions"], [])
        st, doc = _req(self.base, "GET", "/v1/reports", token=self.admin)
        self.assertEqual(doc["reports"], [])
        st, doc = _req(self.base, "GET", "/v1/tenants", token=self.admin)
        self.assertEqual(
            [t["id"] for t in doc["tenants"] if t["id"] == "t-1"], []
        )
        # audit chain kept + verified; offboard event recorded
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertTrue(doc["verified"])
        acts = [e["action"] for e in doc["events"]]
        self.assertIn("tenant.offboarded", acts)

    def test_offboard_unknown_404(self):
        st, _ = _req(
            self.base, "DELETE", "/v1/tenants/ghost", token=self.admin
        )
        self.assertEqual(st, 404)

    def test_offboard_admin_only(self):
        self._provision("t-2", "w-2", self.op2)
        st, _ = _req(
            self.base, "DELETE", "/v1/tenants/t-2", token=self.op2
        )
        self.assertEqual(st, 403)
        st, _ = _req(self.base, "DELETE", "/v1/tenants/t-2")
        self.assertEqual(st, 401)
        # still there after refused attempts
        st, doc = _req(self.base, "GET", "/v1/tenants", token=self.admin)
        self.assertIn("t-2", [t["id"] for t in doc["tenants"]])

    def test_wearer_erase_scoped_and_cascades(self):
        self._provision("t-3", "w-3", self.admin)
        self._capture_loop("t-3", "w-3", "d-3", self.admin)
        op3 = mint("ops:t3", "operator", "t-3")
        # foreign operator gets the hide-not-refuse answer
        st, _ = _req(
            self.base, "DELETE", "/v1/wearers/w-3", token=self.op2
        )
        self.assertEqual(st, 404)
        # own-tenant operator erases the data subject
        st, doc = _req(
            self.base, "DELETE", "/v1/wearers/w-3", token=op3
        )
        self.assertEqual(st, 200, doc)
        self.assertEqual(doc["erased"], "w-3")
        self.assertGreaterEqual(doc["removed"].get("sessions", 0), 1)
        st, doc = _req(
            self.base, "GET", "/v1/wearers?tenant=t-3", token=op3
        )
        self.assertEqual(doc["wearers"], [])
        st, doc = _req(
            self.base, "GET", "/v1/audit?tenant=t-3", token=self.admin
        )
        self.assertIn(
            "wearer.erased", [e["action"] for e in doc["events"]]
        )

    def test_inquiry_erase(self):
        st, inq = _req(self.base, "POST", "/v1/inquiries", {
            "name": "Erase Me", "organization": "X",
            "email": "erase@x.example", "interest": "pilot",
            "message": "gdpr",
        })
        self.assertEqual(st, 201)
        qid = inq["id"]
        st, _ = _req(
            self.base, "DELETE", f"/v1/inquiries/{qid}", token=self.op1
        )
        self.assertEqual(st, 403)
        st, doc = _req(
            self.base, "DELETE", f"/v1/inquiries/{qid}", token=self.admin
        )
        self.assertEqual(st, 200)
        self.assertEqual(doc["erased"], qid)
        st, doc = _req(
            self.base, "GET", "/v1/inquiries", token=self.admin
        )
        self.assertNotIn(qid, [q["id"] for q in doc["inquiries"]])
        st, _ = _req(
            self.base, "DELETE", f"/v1/inquiries/{qid}", token=self.admin
        )
        self.assertEqual(st, 404)
        st, doc = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertIn(
            "inquiry.erased", [e["action"] for e in doc["events"]]
        )


class TestExport(unittest.TestCase):
    """GET /v1/export — the HTTP surface of src.export."""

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
        cls.admin = mint("ops:admin", "admin")
        cls.op1 = mint("ops:t9", "operator", "t-9")
        cls.op2 = mint("ops:t8", "operator", "t-8")
        st, _ = _req(cls.base, "POST", "/v1/tenants", {
            "record": {
                "type": "Tenant", "id": "t-9", "slug": "t_9",
                "display_name": "Nine", "created_at": T,
            }, "at": T}, token=cls.admin)
        assert st == 201
        st, _ = _req(cls.base, "POST", "/v1/wearers", {
            "record": {
                "type": "Wearer", "id": "w-9", "tenant_id": "t-9",
                "external_ref": "mrn-w-9", "display_name": "Nine",
            }, "at": T}, token=cls.admin)
        assert st == 201

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.thread.join()

    def test_operator_export_pinned_to_own_tenant(self):
        st, doc = _req(self.base, "GET", "/v1/export", token=self.op1)
        self.assertEqual(st, 200, doc)
        self.assertEqual(doc["manifest"]["tenant_id"], "t-9")
        self.assertTrue(
            doc["manifest"]["checksums"], "no checksums emitted"
        )
        bundle = ExportBundle.from_bytes(
            json.dumps(doc).encode("utf-8")
        )
        self.assertTrue(verify_bundle(bundle))
        kinds = {r.split(":")[0] for r in doc["manifest"]["checksums"]}
        self.assertIn("Tenant", kinds)
        self.assertIn("Wearer", kinds)

    def test_admin_export_requires_tenant_param(self):
        st, _ = _req(self.base, "GET", "/v1/export", token=self.admin)
        self.assertEqual(st, 400)
        st, doc = _req(
            self.base, "GET", "/v1/export?tenant=t-9", token=self.admin
        )
        self.assertEqual(st, 200)
        self.assertEqual(doc["manifest"]["tenant_id"], "t-9")

    def test_export_audit_event(self):
        _st, doc = _req(self.base, "GET", "/v1/audit", token=self.admin)
        self.assertIn(
            "tenant.exported", [e["action"] for e in doc["events"]]
        )


if __name__ == "__main__":
    unittest.main()
