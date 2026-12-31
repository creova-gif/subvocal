"""HTTP contract tests for srv.api (M2->M3), memory store."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from benchmarks.corpus import baseline_lexicon, factory_channels
from ee.license import Tier, issue_license
from src.schemas import to_dict
from srv.api import create_server, guard_bind_safety
from srv.store import MemoryStore

SECRET = "-".join(("api", "test", "secret"))  # noqa: FLY002
T = "2026-12-26T10:00:00Z"


def _req(base: str, method: str, path: str, body=None,
         headers: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-Actor": "test-actor",
            **(headers or {}),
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
        "enrolled_at": T,
    }


def tenant_doc(tid: str = "t-1") -> dict:
    return {
        "type": "Tenant", "id": tid, "slug": tid.replace("-", "_"),
        "display_name": f"Tenant {tid}", "created_at": T,
    }


def wearer_doc(wid: str = "w-1", tid: str = "t-1") -> dict:
    return {
        "type": "Wearer", "id": wid, "tenant_id": tid,
        "external_ref": f"mrn-{wid}", "display_name": f"Wearer {wid}",
    }


def provision_org(base: str, tid: str = "t-1",
                  wid: str = "w-1") -> None:
    _req(base, "POST", "/v1/tenants",
         {"record": tenant_doc(tid), "at": T})
    _req(base, "POST", "/v1/wearers",
         {"record": wearer_doc(wid, tid), "at": T})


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


class ApiFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.httpd = create_server(cls.store, port=0, secret=SECRET)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever)
        cls.thread.daemon = True
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(timeout=2)


class TestLifecycle(ApiFixture):
    def test_full_capture_loop_over_http(self):
        provision_org(self.base)
        # enroll
        s, d = _req(self.base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        self.assertEqual(s, 201, d)
        self.assertEqual(d["id"], "d-1")

        # lexicon
        s, lx = _req(self.base, "POST", "/v1/lexicons",
                     {"record": to_dict(baseline_lexicon()), "at": T})
        self.assertEqual(s, 201, lx)

        # open session
        s, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-1", "device_id": "d-1", "wearer_id": "w-1",
            "environment": "factory",
            "channels": channels_doc(),
            "started_at": "2026-12-26T10:05:00Z",
        })
        self.assertEqual(s, 201, sess)
        sid = sess["id"]

        # close with signal refs
        s, closed = _req(self.base, "POST", f"/v1/sessions/{sid}/close", {
            "signal_refs": [{
                "window": {"start_ms": 0, "end_ms": 4200},
                "signal_hash": "d" * 64,
                "channel_count": len(channels_doc()),
            }],
            "ended_at": "2026-12-26T10:10:00Z",
        })
        self.assertEqual(s, 200, closed)
        self.assertEqual(closed["status"], "closed")

        # decode
        s, rep = _req(self.base, "POST", f"/v1/sessions/{sid}/decode", {
            "decoder_profile": "baseline_en_commands",
            "model_version": "baseline-en-0.1.0",
            "lexicon_id": baseline_lexicon().id,
            "hypotheses": [
                {"window_start_ms": 0, "window_end_ms": 1400,
                 "transcript": "acknowledge alert", "confidence": 0.9},
                {"window_start_ms": 1400, "window_end_ms": 2800,
                 "transcript": "status report", "confidence": 0.85},
            ],
            "created_at": "2026-12-26T10:12:00Z",
            "result_tag": "pilot",
        })
        self.assertEqual(s, 201, rep)
        self.assertEqual(rep["result_tag"], "pilot")

        # read paths
        s, got = _req(self.base, "GET", f"/v1/reports/{rep['id']}")
        self.assertEqual(s, 200)
        self.assertEqual(got["session_id"], sid)
        s, sessions = _req(self.base, "GET", "/v1/sessions")
        self.assertEqual(s, 200)
        self.assertEqual(len(sessions["sessions"]), 1)
        s, health = _req(self.base, "GET", "/healthz")
        self.assertEqual(s, 200)
        self.assertTrue(health["ok"])

        # store got the write-through rows (2 org + 5 engine events)
        self.assertIn(sid, self.store.sessions)
        self.assertIn(rep["id"], self.store.reports)
        self.assertEqual(len(self.store.signal_refs[sid]), 1)
        self.assertEqual(len(self.store.audit_events), 7)


class TestValidation(ApiFixture):
    def test_bad_body_and_unknown_routes(self):
        s, e = _req(self.base, "POST", "/v1/devices", {"record": {}})
        self.assertEqual(s, 400)
        s, e = _req(self.base, "GET", "/v1/nope")
        self.assertEqual(s, 404, e)

    def test_cross_tenant_session_rejected(self):
        provision_org(self.base)
        provision_org(self.base, tid="t-OTHER", wid="w-other")
        s, _ = _req(self.base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        s, e = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-OTHER", "device_id": "d-1",
            "wearer_id": "w-1", "environment": "factory",
            "channels": channels_doc(),
            "started_at": "2026-12-26T10:05:00Z",
        })
        self.assertEqual(s, 409, e)
        self.assertIn("isolation", e["error"])

    def test_close_requires_refs(self):
        provision_org(self.base)
        s, _ = _req(self.base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        s, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-1", "device_id": "d-1", "wearer_id": "w-1",
            "environment": "factory", "channels": channels_doc(),
            "started_at": "2026-12-26T10:06:00Z",
        })
        s, e = _req(self.base, "POST",
                    f"/v1/sessions/{sess['id']}/close",
                    {"signal_refs": [], "ended_at": T})
        self.assertEqual(s, 409, e)

    def test_bad_decoder_profile_400(self):
        provision_org(self.base)
        s, _ = _req(self.base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        s, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-1", "device_id": "d-1", "wearer_id": "w-1",
            "environment": "factory", "channels": channels_doc(),
            "started_at": "2026-12-26T10:07:00Z",
        })
        _req(self.base, "POST", f"/v1/sessions/{sess['id']}/close", {
            "signal_refs": [{
                "window": {"start_ms": 0, "end_ms": 100},
                "signal_hash": "e" * 64, "channel_count": 1,
            }],
            "ended_at": T,
        })
        s, e = _req(self.base, "POST",
                    f"/v1/sessions/{sess['id']}/decode", {
                        "decoder_profile": "nope",
                        "model_version": "m", "lexicon_id": "x",
                        "hypotheses": [], "created_at": T,
                    })
        self.assertEqual(s, 400, e)


class TestProvisioning(ApiFixture):
    def test_provision_tenant_and_wearer(self):
        s, t = _req(self.base, "POST", "/v1/tenants",
                    {"record": tenant_doc("t-prov"), "at": T})
        self.assertEqual(s, 201, t)
        s, w = _req(self.base, "POST", "/v1/wearers",
                    {"record": wearer_doc("w-prov", "t-prov"), "at": T})
        self.assertEqual(s, 201, w)
        s, ts = _req(self.base, "GET", "/v1/tenants")
        self.assertIn("t-prov", {x["id"] for x in ts["tenants"]})
        s, ws = _req(self.base, "GET", "/v1/wearers?tenant=t-prov")
        self.assertEqual([w["id"] for w in ws["wearers"]], ["w-prov"])
        # audit attestation for both rows
        actions = {e.action for e in self.store.audit_events[-2:]}
        self.assertEqual(
            actions, {"tenant.provisioned", "wearer.enrolled"}
        )

    def test_wearer_requires_known_tenant(self):
        s, e = _req(self.base, "POST", "/v1/wearers",
                    {"record": wearer_doc("w-orphan", "t-GHOST"), "at": T})
        self.assertEqual(s, 404, e)

    def test_conflicting_provision_409s(self):
        s, _ = _req(self.base, "POST", "/v1/tenants",
                    {"record": tenant_doc("t-dup"), "at": T})
        self.assertEqual(s, 201)
        # identical re-post is idempotent
        s, _ = _req(self.base, "POST", "/v1/tenants",
                    {"record": tenant_doc("t-dup"), "at": T})
        self.assertEqual(s, 201)
        changed = dict(tenant_doc("t-dup"), display_name="Other Name")
        s, e = _req(self.base, "POST", "/v1/tenants",
                    {"record": changed, "at": T})
        self.assertEqual(s, 409, e)

    def test_session_requires_provisioned_org_rows(self):
        s, _ = _req(self.base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        s, e = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-GHOST", "device_id": "d-1",
            "wearer_id": "w-1", "environment": "factory",
            "channels": channels_doc(),
            "started_at": "2026-12-26T10:20:00Z",
        })
        self.assertEqual(s, 404, e)
        self.assertIn("unknown tenant", e["error"])
        _req(self.base, "POST", "/v1/tenants",
             {"record": tenant_doc("t-2"), "at": T})
        s, e = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-2", "device_id": "d-1",
            "wearer_id": "w-GHOST", "environment": "factory",
            "channels": channels_doc(),
            "started_at": "2026-12-26T10:20:00Z",
        })
        self.assertEqual(s, 404, e)
        self.assertIn("unknown wearer", e["error"])

    def test_cross_tenant_wearer_rejected(self):
        provision_org(self.base, tid="t-a", wid="w-a")
        s, _ = _req(self.base, "POST", "/v1/tenants",
                    {"record": tenant_doc("t-b"), "at": T})
        dev = dict(device_doc(), id="d-b", serial="SV-B-1",
                   tenant_id="t-b")
        s, _ = _req(self.base, "POST", "/v1/devices",
                    {"record": dev, "at": T})
        s, e = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-b", "device_id": "d-b",
            "wearer_id": "w-a", "environment": "clinic",
            "channels": channels_doc(),
            "started_at": "2026-12-26T10:21:00Z",
        })
        self.assertEqual(s, 409, e)
        self.assertIn("isolation", e["error"])


class TestPackInstall(ApiFixture):
    def _pack_doc(self) -> dict:
        return {
            "key": "ee/es-e2e", "language": "es",
            "verified_by": "ling-review@subvocal",
            "evidence": "verified-es-utterances",
            "lexicon": {
                "type": "CommandLexicon", "id": "lx-es-api",
                "library_key": "ee/es-baseline-commands", "version": 1,
                "language": "es",
                "decoder_profile": "multilingual_transfer",
                "commands": ["confirmar alerta", "estado del tablero"],
                "result_tag": "laboratory",
            },
        }

    def test_install_requires_license(self):
        s, e = _req(self.base, "POST", "/v1/packs/install",
                    {"record": self._pack_doc(), "at": T})
        self.assertEqual(s, 403, e)

    def test_install_with_enterprise_license(self):
        s, r = _req(self.base, "POST", "/v1/packs/install",
                    {"record": self._pack_doc(), "at": T},
                    headers={"X-License": license_token()})
        self.assertEqual(s, 201, r)
        self.assertEqual(r["installed"], "ee/es-e2e")
        s, lexicons = _req(self.base, "GET", "/v1/lexicons")
        self.assertIn("lx-es-api", {lx["id"] for lx in lexicons["lexicons"]})

    def test_install_with_bad_license_rejected(self):
        bad = issue_license(
            licensee="acme", tier=Tier.DEVELOPER,
            issued_at="2020-01-01", expires_at="2021-01-01",
            secret=SECRET,
        )
        s, e = _req(self.base, "POST", "/v1/packs/install",
                    {"record": self._pack_doc(), "at": T},
                    headers={"X-License": bad})
        self.assertEqual(s, 403, e)


class TestRestartDurability(unittest.TestCase):
    def test_second_server_rehydrates_from_store(self):
        store = MemoryStore()
        h1 = create_server(store, port=0, secret=SECRET)
        t1 = threading.Thread(target=h1.serve_forever, daemon=True)
        t1.start()
        base = f"http://127.0.0.1:{h1.server_address[1]}"
        s, _ = _req(base, "POST", "/v1/tenants",
                    {"record": tenant_doc(), "at": T})
        self.assertEqual(s, 201)
        s, _ = _req(base, "POST", "/v1/devices",
                    {"record": device_doc(), "at": T})
        h1.shutdown()
        t1.join(timeout=2)

        # boot a second server on the same store
        h2 = create_server(store, port=0, secret=SECRET)
        t2 = threading.Thread(target=h2.serve_forever, daemon=True)
        t2.start()
        base2 = f"http://127.0.0.1:{h2.server_address[1]}"
        try:
            s, devices = _req(base2, "GET", "/v1/devices")
            self.assertEqual(s, 200)
            self.assertIn("d-1", {d["id"] for d in devices["devices"]})
        finally:
            h2.shutdown()
            t2.join(timeout=2)


class TestBindGuard(unittest.TestCase):
    """Fail-closed: an open API may never bind beyond loopback."""

    def test_exposed_bind_without_auth_refuses(self):
        for host in ("0.0.0.0", "::", "", " 0.0.0.0 "):
            with self.assertRaises(SystemExit, msg=host):
                guard_bind_safety(
                    host, auth_required=False, allow_open=False
                )

    def test_exposed_bind_with_auth_passes(self):
        guard_bind_safety(
            "0.0.0.0", auth_required=True, allow_open=False
        )

    def test_exposed_bind_with_allow_open_passes(self):
        guard_bind_safety(
            "0.0.0.0", auth_required=False, allow_open=True
        )

    def test_loopback_never_blocked(self):
        for host in ("127.0.0.1", "localhost", "::1"):
            guard_bind_safety(
                host, auth_required=False, allow_open=False
            )


if __name__ == "__main__":
    unittest.main()
