"""Proof-of-decode share tests (M2->M3).

Exercises the license-gated share endpoint and the public, redacted
/v1/share/{token} view over the real wire.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request

from benchmarks.corpus import baseline_lexicon, factory_channels
from ee.license import Tier, issue_license
from src.schemas import to_dict
from srv.api import create_server
from srv.share import mint_share_token
from srv.store import MemoryStore

SECRET = "-".join(("api", "test", "secret"))  # noqa: FLY002
NOW = "2026-12-26T11:00:00Z"


def _req(base: str, method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-Actor": "test-actor",
        },
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def device_doc() -> dict:
    return {
        "type": "Device", "id": "d-1", "tenant_id": "t-1",
        "serial": "SV-ACME-001", "hardware_rev": "1.0",
        "firmware_version": "1.0", "site_label": "line-3",
        "enrolled_at": NOW,
    }


def channels_doc() -> list[dict]:
    return [
        {"site": c.site.value, "gain": c.gain,
         "sample_rate_hz": c.sample_rate_hz}
        for c in factory_channels()
    ]


def license_token() -> str:
    return issue_license(
        licensee="acme", tier=Tier.ENTERPRISE,
        issued_at="2026-12-01T00:00:00Z",
        expires_at="2027-12-01T00:00:00Z", secret=SECRET,
    )


class ShareTestCase(unittest.TestCase):
    n = 0

    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.httpd = create_server(cls.store, port=0, secret=SECRET)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.daemon = True
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(timeout=2)

    def _report_id(self) -> str:
        # deterministic ids → vary started_at per call
        type(self).n += 1
        _req(self.base, "POST", "/v1/tenants", {"record": {
            "type": "Tenant", "id": "t-1", "slug": "t_1",
            "display_name": "T1", "created_at": NOW,
        }, "at": NOW})
        _req(self.base, "POST", "/v1/wearers", {"record": {
            "type": "Wearer", "id": "w-1", "tenant_id": "t-1",
            "external_ref": "mrn-w-1", "display_name": "W1",
        }, "at": NOW})
        started = f"2026-12-26T10:{type(self).n % 60:02d}:00Z"
        dev = dict(device_doc(), id=f"d-share-{type(self).n}",
                   serial=f"SV-SHARE-{type(self).n}")
        s, r = _req(self.base, "POST", "/v1/devices",
                    {"record": dev, "at": NOW})
        self.assertEqual(s, 201, r)
        lx = baseline_lexicon()
        lx_doc = to_dict(lx)
        lx_doc["id"] = f"lx-share-{type(self).n}"
        lx_doc["version"] = 100 + type(self).n
        s, r = _req(self.base, "POST", "/v1/lexicons",
                    {"record": lx_doc, "at": NOW})
        self.assertEqual(s, 201, r)
        s, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-1", "device_id": dev["id"],
            "wearer_id": "w-1", "environment": "factory",
            "channels": channels_doc(), "started_at": started,
        })
        self.assertEqual(s, 201, sess)
        sid = sess["id"]
        s, r = _req(self.base, "POST", f"/v1/sessions/{sid}/close", {
            "signal_refs": [{
                "window": {"start_ms": 0, "end_ms": 3000},
                "signal_hash": "cd" * 32,
                "channel_count": len(channels_doc()),
            }],
            "ended_at": NOW,
        })
        self.assertEqual(s, 200, r)
        s, rep = _req(self.base, "POST", f"/v1/sessions/{sid}/decode", {
            "decoder_profile": "baseline_en_commands",
            "model_version": "baseline-en-0.1.0",
            "lexicon_id": lx_doc["id"],
            "hypotheses": [{
                "window_start_ms": 0, "window_end_ms": 1500,
                "transcript": "acknowledge alert", "confidence": 0.9,
            }],
            "created_at": NOW,
        })
        self.assertEqual(s, 201, rep)
        return str(rep["id"])

    def test_share_flow_public_proof(self):
        rid = self._report_id()
        s, doc = _req(self.base, "POST", f"/v1/reports/{rid}/share",
                      {"license": license_token(), "now": NOW})
        self.assertEqual(s, 201, doc)
        self.assertEqual(doc["report_id"], rid)
        self.assertTrue(doc["path"].startswith("/v1/share/"))

        s, proof = _req(self.base, "GET", f"/v1/share/{doc['token']}")
        self.assertEqual(s, 200, proof)
        self.assertEqual(proof["type"], "ProofOfDecode")
        self.assertEqual(proof["report_id"], rid)
        self.assertEqual(proof["model_version"], "baseline-en-0.1.0")
        metrics = {m["name"]: m["value"] for m in proof["metrics"]}
        self.assertIn("utterance_count", metrics)
        # redaction: no tenant internals, wearer ids, or signal hashes
        blob = json.dumps(proof)
        for leak in ("tenant_id", "wearer", "t-1", "signal_hash",
                     "transcript"):
            self.assertNotIn(leak, blob)
        att = proof["attestation"]
        self.assertEqual(att["action"], "session.decoded")
        self.assertTrue(att["digest"])

    def test_share_requires_license(self):
        rid = self._report_id()
        s, _ = _req(self.base, "POST", f"/v1/reports/{rid}/share",
                    {"now": NOW})
        self.assertEqual(s, 400)

    def test_share_forged_license_403(self):
        rid = self._report_id()
        s, _ = _req(self.base, "POST", f"/v1/reports/{rid}/share",
                    {"license": "AAAA.forged", "now": NOW})
        self.assertEqual(s, 403)

    def test_share_expired_license_403(self):
        rid = self._report_id()
        lic = issue_license(
            licensee="acme", tier=Tier.ENTERPRISE,
            issued_at="2026-01-01T00:00:00Z",
            expires_at="2026-06-01T00:00:00Z", secret=SECRET,
        )
        s, _ = _req(self.base, "POST", f"/v1/reports/{rid}/share",
                    {"license": lic, "now": NOW})
        self.assertEqual(s, 403)

    def test_share_wrong_tier_403(self):
        rid = self._report_id()
        lic = issue_license(
            licensee="dev-shop", tier=Tier.DEVELOPER,
            issued_at="2026-01-01T00:00:00Z",
            expires_at="2027-01-01T00:00:00Z", secret=SECRET,
        )
        s, err = _req(self.base, "POST", f"/v1/reports/{rid}/share",
                      {"license": lic, "now": NOW})
        self.assertEqual(s, 403, err)

    def test_share_unknown_report_404(self):
        s, _ = _req(self.base, "POST", "/v1/reports/rep_missing/share",
                    {"license": license_token(), "now": NOW})
        self.assertEqual(s, 404)

    def test_share_no_secret_configured_403(self):
        httpd = create_server(MemoryStore(), port=0)  # no secret
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            s, err = _req(
                f"http://127.0.0.1:{httpd.server_address[1]}",
                "POST", "/v1/reports/rep_x/share",
                {"license": license_token(), "now": NOW},
            )
            self.assertEqual(s, 403)
            self.assertIn("not configured", err["error"])
        finally:
            httpd.shutdown()
            t.join(timeout=2)

    def test_public_proof_forged_token_403(self):
        s, _ = _req(self.base, "GET", "/v1/share/AAAA.forged")
        self.assertEqual(s, 403)

    def test_public_proof_unknown_report_404(self):
        # a properly-signed token for a report that doesn't exist
        token = mint_share_token(
            report_id="rep_missing", issued_at=NOW, secret=SECRET
        )
        s, _ = _req(self.base, "GET", f"/v1/share/{token}")
        self.assertEqual(s, 404)


if __name__ == "__main__":
    unittest.main()
