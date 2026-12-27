"""Caller-auth tests: srv.auth token unit tests + srv.api wire
scoping tests (SUBVOCAL_API_AUTH=required mode), memory store."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from benchmarks.corpus import baseline_lexicon
from src.schemas import to_dict
from srv.api import create_server
from srv.auth import (
    AuthError,
    mint_caller_token,
    verify_caller_token,
)
from srv.share import mint_share_token
from srv.store import MemoryStore

SECRET = "-".join(("api", "auth", "test", "secret"))  # noqa: FLY002
T = "2026-12-26T10:00:00Z"
EXP = "2030-01-01T00:00:00Z"


def mint(actor: str, role: str, tenant: str | None = None,
         secret: str = SECRET, expires: str = EXP) -> str:
    return mint_caller_token(
        actor=actor, tenant_id=tenant, role=role,
        issued_at=T, expires_at=expires, secret=secret,
    )


def _req(base: str, method: str, path: str, body=None,
         token: str | None = None, raw_auth: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json",
               "X-Actor": "header:forge"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    elif raw_auth is not None:
        headers["Authorization"] = raw_auth
    req = urllib.request.Request(
        base + path, data=data, method=method, headers=headers,
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def tenant_doc(tid: str) -> dict:
    return {
        "type": "Tenant", "id": tid, "slug": tid.replace("-", "_"),
        "display_name": f"Tenant {tid}", "created_at": T,
    }


def wearer_doc(wid: str, tid: str) -> dict:
    return {
        "type": "Wearer", "id": wid, "tenant_id": tid,
        "external_ref": f"mrn-{wid}", "display_name": f"Wearer {wid}",
    }


def device_doc(did: str, tid: str) -> dict:
    return {
        "type": "Device", "id": did, "tenant_id": tid,
        "serial": f"SV-{did}", "hardware_rev": "1.0",
        "firmware_version": "1.0", "site_label": "line-3",
        "enrolled_at": T,
    }


def session_body(tid: str, did: str, wid: str) -> dict:
    return {
        "tenant_id": tid, "device_id": did, "wearer_id": wid,
        "environment": "factory",
        "channels": [{"site": "masseter_l", "gain": 1.0,
                      "sample_rate_hz": 1000}],
        "started_at": T,
    }


def close_body() -> dict:
    return {
        "signal_refs": [{
            "window": {"start_ms": 0, "end_ms": 400},
            "signal_hash": "ab" * 32, "channel_count": 1,
        }],
        "ended_at": "2026-12-26T10:05:00Z",
    }


def decode_body(lexicon_id: str) -> dict:
    return {
        "decoder_profile": "baseline_en_commands",
        "model_version": "sv-1.0.0",
        "lexicon_id": lexicon_id,
        "hypotheses": [{
            "window_start_ms": 0, "window_end_ms": 400,
            "transcript": "stop the line", "confidence": 0.91,
        }],
        "created_at": "2026-12-26T10:06:00Z",
        "result_tag": "synthetic",
    }


class TestCallerTokens(unittest.TestCase):
    """Unit-level mint/verify behavior."""

    def test_operator_roundtrip(self):
        tok = mint("ops:amina", "operator", "t-1")
        c = verify_caller_token(tok, SECRET, now=T)
        self.assertEqual(c.actor, "ops:amina")
        self.assertEqual(c.tenant_id, "t-1")
        self.assertEqual(c.role, "operator")
        self.assertFalse(c.is_admin())
        self.assertTrue(c.sees("t-1"))
        self.assertFalse(c.sees("t-2"))

    def test_admin_roundtrip(self):
        tok = mint("ops:root", "admin")
        c = verify_caller_token(tok, SECRET, now=T)
        self.assertIsNone(c.tenant_id)
        self.assertTrue(c.is_admin())
        self.assertTrue(c.sees("any-tenant"))

    def test_admin_rejects_tenant_and_operator_requires_one(self):
        with self.assertRaises(AuthError):
            mint("x", "admin", "t-1")
        with self.assertRaises(AuthError):
            mint("x", "operator")

    def test_unknown_role_rejected(self):
        with self.assertRaises(AuthError):
            mint("x", "reader", "t-1")

    def test_expired(self):
        tok = mint("a", "operator", "t-1", expires="2026-12-27T00:00:00Z")
        with self.assertRaises(AuthError):
            verify_caller_token(tok, SECRET, now="2026-12-28T00:00:00Z")

    def test_mint_rejects_backwards_expiry(self):
        with self.assertRaises(AuthError):
            mint("a", "operator", "t-1", expires="2020-01-01T00:00:00Z")

    def test_wrong_secret(self):
        tok = mint("a", "operator", "t-1")
        with self.assertRaises(AuthError):
            verify_caller_token(tok, "other-secret", now=T)

    def test_tampered_payload(self):
        tok = mint("a", "operator", "t-1")
        payload_b64, _ = tok.split(".", 1)
        other = mint("a", "admin", secret=SECRET)
        forged = f"{other.split('.')[0]}.{payload_b64[:8]}"
        with self.assertRaises(AuthError):
            verify_caller_token(forged, SECRET, now=T)

    def test_malformed(self):
        for bad in ("", "nosplit", "a.b.c", "####.deadbeef"):
            with self.assertRaises(AuthError, msg=bad):
                verify_caller_token(bad, SECRET, now=T)

    def test_domain_separation(self):
        """A share token (same secret, different kind) is not a caller."""
        share = mint_share_token(
            report_id="r-1", issued_at=T, secret=SECRET
        )
        with self.assertRaises(AuthError):
            verify_caller_token(share, SECRET, now=T)


class TestAuthWire(unittest.TestCase):
    """HTTP scoping with auth_required=True."""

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
        # admin provisions the org topology
        for tid in ("t-1", "t-2"):
            st, _ = _req(cls.base, "POST", "/v1/tenants",
                         {"record": tenant_doc(tid), "at": T},
                         token=cls.admin)
            assert st == 201, (tid, st)
        for tid, wid, did, tok in (
            ("t-1", "w-1", "d-1", cls.op1),
            ("t-2", "w-2", "d-2", cls.op2),
        ):
            for path, doc in (("/v1/wearers", wearer_doc(wid, tid)),
                              ("/v1/devices", device_doc(did, tid))):
                st, r = _req(cls.base, "POST", path,
                             {"record": doc, "at": T}, token=tok)
                assert st == 201, (path, st, r)
        # admin registers the platform lexicon
        lx = baseline_lexicon()
        st, r = _req(cls.base, "POST", "/v1/lexicons",
                     {"record": to_dict(lx), "at": T}, token=cls.admin)
        assert st == 201, (st, r)
        cls.lexicon_id = lx.id

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    # -- the gate -------------------------------------------------

    def test_unauthenticated_is_401(self):
        st, r = _req(self.base, "GET", "/v1/sessions")
        self.assertEqual(st, 401)
        self.assertIn("error", r)
        st, _ = _req(self.base, "POST", "/v1/sessions",
                     session_body("t-1", "d-1", "w-1"))
        self.assertEqual(st, 401)

    def test_bad_and_expired_tokens_401(self):
        st, _ = _req(self.base, "GET", "/v1/sessions",
                     raw_auth="Bearer " + ".".join(("junk", "junk")))  # noqa: FLY002
        self.assertEqual(st, 401)
        stale = mint("ops:old", "operator", "t-1",
                     expires="2026-12-26T12:00:00Z")
        st, _ = _req(self.base, "GET", "/v1/sessions", token=stale)
        self.assertEqual(st, 401)
        st, _ = _req(self.base, "GET", "/v1/sessions",
                     raw_auth="Token abc")
        self.assertEqual(st, 401)

    def test_public_routes_stay_open(self):
        st, r = _req(self.base, "GET", "/healthz")
        self.assertEqual(st, 200)
        self.assertTrue(r["ok"])
        st, _ = _req(self.base, "GET", "/v1/share/junk.token")
        self.assertEqual(st, 403)  # share verify, not the auth gate

    # -- admin vs operator write surfaces --------------------------

    def test_operator_cannot_provision_tenants_or_lexicons(self):
        st, _ = _req(self.base, "POST", "/v1/tenants",
                     {"record": tenant_doc("t-9"), "at": T},
                     token=self.op1)
        self.assertEqual(st, 403)
        st, _ = _req(self.base, "POST", "/v1/lexicons",
                     {"record": to_dict(baseline_lexicon()), "at": T},
                     token=self.op1)
        self.assertEqual(st, 403)
        st, _ = _req(self.base, "GET", "/v1/tenants", token=self.op1)
        self.assertEqual(st, 403)
        st, r = _req(self.base, "GET", "/v1/tenants", token=self.admin)
        self.assertEqual(st, 200)
        self.assertEqual(len(r["tenants"]), 2)

    def test_operator_write_scope(self):
        # own tenant: fine
        st, _ = _req(self.base, "POST", "/v1/wearers",
                     {"record": wearer_doc("w-1b", "t-1"), "at": T},
                     token=self.op1)
        self.assertEqual(st, 201)
        # foreign tenant: refused
        st, _ = _req(self.base, "POST", "/v1/wearers",
                     {"record": wearer_doc("w-1x", "t-2"), "at": T},
                     token=self.op1)
        self.assertEqual(st, 403)
        st, _ = _req(self.base, "POST", "/v1/devices",
                     {"record": device_doc("d-x", "t-2"), "at": T},
                     token=self.op1)
        self.assertEqual(st, 403)
        # open a session in a foreign tenant: refused
        st, _ = _req(self.base, "POST", "/v1/sessions",
                     session_body("t-2", "d-2", "w-2"), token=self.op1)
        self.assertEqual(st, 403)

    def test_device_enroll_requires_known_tenant(self):
        st, r = _req(self.base, "POST", "/v1/devices",
                     {"record": device_doc("d-ghost", "t-ghost"),
                      "at": T},
                     token=self.admin)
        self.assertEqual(st, 404)
        self.assertIn("unknown tenant", r["error"])

    # -- scoping on reads -------------------------------------------

    def test_lists_filter_to_caller_tenant(self):
        st, r = _req(self.base, "GET", "/v1/wearers", token=self.op1)
        self.assertEqual(st, 200)
        self.assertTrue(all(w["tenant_id"] == "t-1"
                            for w in r["wearers"]))
        # a foreign ?tenant= param is ignored, not honored
        st, r = _req(self.base, "GET", "/v1/wearers?tenant=t-2",
                     token=self.op1)
        self.assertEqual(st, 200)
        self.assertTrue(all(w["tenant_id"] == "t-1"
                            for w in r["wearers"]))
        st, r = _req(self.base, "GET", "/v1/wearers?tenant=t-2",
                     token=self.admin)
        self.assertTrue(all(w["tenant_id"] == "t-2"
                            for w in r["wearers"]))
        st, r = _req(self.base, "GET", "/v1/devices", token=self.op1)
        self.assertEqual([d["id"] for d in r["devices"]], ["d-1"])

    def test_cross_tenant_resources_404(self):
        # t-2 operator runs a full session under its own token
        st, sess = _req(self.base, "POST", "/v1/sessions",
                        session_body("t-2", "d-2", "w-2"),
                        token=self.op2)
        self.assertEqual(st, 201)
        sid = sess["id"]
        # t-1 operator sees nothing of it — existence isn't revealed
        st, _ = _req(self.base, "GET", f"/v1/sessions/{sid}",
                     token=self.op1)
        self.assertEqual(st, 404)
        st, _ = _req(self.base, "POST", f"/v1/sessions/{sid}/close",
                     close_body(), token=self.op1)
        self.assertEqual(st, 404)
        st, _ = _req(self.base, "POST", f"/v1/sessions/{sid}/decode",
                     decode_body(self.lexicon_id), token=self.op1)
        self.assertEqual(st, 404)
        st, r = _req(self.base, "GET", "/v1/sessions", token=self.op1)
        self.assertNotIn(sid, [s["id"] for s in r["sessions"]])
        # the owning operator completes it normally
        st, _ = _req(self.base, "POST", f"/v1/sessions/{sid}/close",
                     close_body(), token=self.op2)
        self.assertEqual(st, 200)
        st, rep = _req(self.base, "POST", f"/v1/sessions/{sid}/decode",
                       decode_body(self.lexicon_id), token=self.op2)
        self.assertEqual(st, 201)
        st, _ = _req(self.base, "GET", f"/v1/reports/{rep['id']}",
                     token=self.op1)
        self.assertEqual(st, 404)
        st, r = _req(self.base, "GET", f"/v1/reports/{rep['id']}",
                     token=self.op2)
        self.assertEqual(st, 200)
        self.assertEqual(r["id"], rep["id"])
        # list endpoint: scoped to the caller's tenant
        st, r = _req(self.base, "GET", "/v1/reports", token=self.op1)
        self.assertEqual(st, 200)
        self.assertNotIn(rep["id"], [x["id"] for x in r["reports"]])
        st, r = _req(self.base, "GET", "/v1/reports", token=self.op2)
        self.assertIn(rep["id"], [x["id"] for x in r["reports"]])

    def test_calibration_round_scope(self):
        st, sess = _req(self.base, "POST", "/v1/sessions",
                        session_body("t-1", "d-1", "w-1"),
                        token=self.op1)
        self.assertEqual(st, 201)
        body = {
            "session_id": sess["id"], "ordinal": 0,
            "hypotheses": [], "expected": [], "license": "x",
        }
        st, _ = _req(self.base, "POST", "/v1/calibration/rounds",
                     body, token=self.op2)
        self.assertEqual(st, 404)

    def test_calibration_report_scope(self):
        st, _ = _req(
            self.base, "GET",
            "/v1/calibration?wearer=w-2&tag=synthetic&license=x",
            token=self.op1,
        )
        self.assertEqual(st, 404)


class TestOpenModeUnchanged(unittest.TestCase):
    """auth_required=False keeps the pre-ADR-014 contract."""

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
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_no_token_needed_and_admin_paths_open(self):
        st, _ = _req(self.base, "POST", "/v1/tenants",
                     {"record": tenant_doc("t-1"), "at": T})
        self.assertEqual(st, 201)
        st, _ = _req(self.base, "GET", "/v1/tenants")
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
