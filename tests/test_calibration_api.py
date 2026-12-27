"""Calibration-pipeline API tests (M2->M3).

Wires ee.calibration into the service layer: license-gated
POST /v1/calibration/rounds records labeled rounds against a session,
and GET /v1/calibration runs calibrate over the persisted rounds.
"""
import json
import threading
import unittest
import urllib.error
import urllib.request

from benchmarks.corpus import factory_channels
from ee.license import Tier, issue_license
from srv.api import create_server
from srv.store import MemoryStore

SECRET = "-".join(("cal", "test", "secret"))  # noqa: FLY002
NOW = "2026-12-26T12:00:00Z"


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


def _license(tier: Tier = Tier.ENTERPRISE,
             expires_at: str = "2027-12-01T00:00:00Z",
             secret: str = SECRET) -> str:
    return issue_license(
        licensee="acme", tier=tier,
        issued_at="2026-12-01T00:00:00Z",
        expires_at=expires_at, secret=secret,
    )


def _round_body(session_id: str, ordinal: int, *,
                transcripts: tuple[str, ...],
                expected: tuple,
                conf: float = 0.9) -> dict:
    return {
        "session_id": session_id,
        "ordinal": ordinal,
        "hypotheses": [
            {
                "window_start_ms": i * 1000,
                "window_end_ms": (i + 1) * 1000,
                "transcript": t,
                "confidence": conf,
            }
            for i, t in enumerate(transcripts)
        ],
        "expected": list(expected),
        "recorded_at": NOW,
        "license": _license(),
    }


class CalibrationApiTest(unittest.TestCase):
    n = 0

    @classmethod
    def setUpClass(cls):
        cls.store = MemoryStore()
        cls.httpd = create_server(cls.store, port=0, secret=SECRET)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(
            target=cls.httpd.serve_forever, daemon=True
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(timeout=2)

    def _session_id(self, wearer: str = "w-cal") -> str:
        type(self).n += 1
        n = type(self).n
        _req(self.base, "POST", "/v1/tenants", {"record": {
            "type": "Tenant", "id": "t-1", "slug": "t_1",
            "display_name": "T1", "created_at": NOW,
        }, "at": NOW})
        s, r = _req(self.base, "POST", "/v1/wearers", {"record": {
            "type": "Wearer", "id": wearer, "tenant_id": "t-1",
            "external_ref": f"mrn-{wearer}", "display_name": wearer,
        }, "at": NOW})
        self.assertEqual(s, 201, r)
        dev = {
            "type": "Device", "id": f"d-cal-{n}", "tenant_id": "t-1",
            "serial": f"SV-CAL-{n}", "hardware_rev": "1.0",
            "firmware_version": "1.0", "site_label": "lab",
            "enrolled_at": NOW,
        }
        s, r = _req(self.base, "POST", "/v1/devices",
                    {"record": dev, "at": NOW})
        self.assertEqual(s, 201, r)
        s, sess = _req(self.base, "POST", "/v1/sessions", {
            "tenant_id": "t-1", "device_id": dev["id"],
            "wearer_id": wearer, "environment": "clinic",
            "channels": [
                {"site": c.site.value, "gain": c.gain,
                 "sample_rate_hz": c.sample_rate_hz}
                for c in factory_channels()
            ],
            "started_at": f"2026-12-26T11:{n % 60:02d}:00Z",
        })
        self.assertEqual(s, 201, sess)
        return str(sess["id"])

    def _record(self, session_id: str, ordinal: int, *,
                transcripts=("acknowledge alert", "status report"),
                expected=("acknowledge", "query"), conf=0.9):
        body = _round_body(
            session_id, ordinal,
            transcripts=transcripts, expected=expected, conf=conf,
        )
        return _req(self.base, "POST", "/v1/calibration/rounds", body)

    def _record_five(self, session_id: str, *, drift: bool = False):
        # rounds 1-4 perfect, round 5 with one miss → accuracy gain 0.5
        for i in range(1, 5):
            s, r = self._record(session_id, i)
            self.assertEqual(s, 201, r)
        s, r = self._record(
            session_id, 5,
            transcripts=("acknowledge alert", "chatter about lunch"),
            expected=("acknowledge", "query"),
        )
        self.assertEqual(s, 201, r)

    def test_record_and_calibrate(self):
        sid = self._session_id(wearer="w-happy")
        self._record_five(sid)
        s, rep = _req(
            self.base, "GET",
            "/v1/calibration?wearer=w-happy&tag=laboratory",
            headers={"X-License": _license()},
        )
        self.assertEqual(s, 200, rep)
        self.assertEqual(rep["wearer_id"], "w-happy")
        self.assertEqual(rep["result_tag"], "laboratory")
        self.assertEqual(len(rep["rounds"]), 5)
        self.assertEqual(rep["rounds"][0]["accuracy"], 1.0)
        # last round: 1 hit / 2 = 0.5 → gain -0.5
        self.assertEqual(rep["rounds"][4]["accuracy"], 0.5)
        self.assertEqual(rep["accuracy_gain"], -0.5)
        # audit attestation: this wearer's 5 rounds, in order
        mine = [
            e for e in self.store.audit_events
            if e.action == "calibration.round.recorded"
            and e.entity_id.startswith("w-happy:")
        ]
        self.assertEqual(len(mine), 5)
        self.assertEqual(
            [e.entity_id for e in mine],
            [f"w-happy:{i}" for i in range(1, 6)],
        )

    def test_record_requires_license(self):
        sid = self._session_id()
        body = _round_body(sid, 1, transcripts=("ack",),
                           expected=("acknowledge",))
        del body["license"]
        s, _ = _req(self.base, "POST", "/v1/calibration/rounds", body)
        self.assertEqual(s, 400)

    def test_record_wrong_tier_403(self):
        sid = self._session_id()
        body = _round_body(sid, 1, transcripts=("ack",),
                           expected=("acknowledge",))
        body["license"] = _license(tier=Tier.DEVELOPER)
        s, _ = _req(self.base, "POST", "/v1/calibration/rounds", body)
        self.assertEqual(s, 403)

    def test_record_expired_license_403(self):
        sid = self._session_id()
        body = _round_body(sid, 1, transcripts=("ack",),
                           expected=("acknowledge",))
        body["license"] = _license(expires_at="2026-06-01T00:00:00Z")
        s, _ = _req(self.base, "POST", "/v1/calibration/rounds", body)
        self.assertEqual(s, 403)

    def test_record_unknown_session_404(self):
        body = _round_body("sess_missing", 1, transcripts=("ack",),
                           expected=("acknowledge",))
        s, _ = _req(self.base, "POST", "/v1/calibration/rounds", body)
        self.assertEqual(s, 404)

    def test_record_mismatched_labels_400(self):
        sid = self._session_id()
        s, _ = self._record(
            sid, 1,
            transcripts=("ack",),
            expected=("acknowledge", "query"),  # 2 labels, 1 hyp
        )
        self.assertEqual(s, 400)

    def test_upsert_latest_wins(self):
        sid = self._session_id(wearer="w-upsert")
        self._record(sid, 1, transcripts=("ack",),
                     expected=("acknowledge",))
        # overwrite ordinal 1 with a different labeled round
        s, r = self._record(sid, 1, transcripts=("mayday now",),
                            expected=("emergency",))
        self.assertEqual(s, 201, r)
        rounds = self.store.list_calibration_rounds("w-upsert")
        self.assertEqual(len(rounds), 1)
        self.assertEqual(rounds[0].hypotheses[0].transcript,
                         "mayday now")

    def test_calibrate_requires_tag_and_wearer(self):
        s, _ = _req(self.base, "GET", "/v1/calibration?wearer=w-x",
                    headers={"X-License": _license()})
        self.assertEqual(s, 400)
        s, _ = _req(self.base, "GET", "/v1/calibration?tag=pilot",
                    headers={"X-License": _license()})
        self.assertEqual(s, 400)

    def test_calibrate_requires_five_rounds(self):
        sid = self._session_id(wearer="w-short")
        self._record(sid, 1)
        self._record(sid, 2)
        s, err = _req(
            self.base, "GET",
            "/v1/calibration?wearer=w-short&tag=pilot",
            headers={"X-License": _license()},
        )
        self.assertEqual(s, 400)
        self.assertIn("5", err["error"])

    def test_calibrate_requires_license(self):
        s, _ = _req(self.base, "GET",
                    "/v1/calibration?wearer=w-x&tag=pilot")
        self.assertEqual(s, 403)

    def test_calibrate_wrong_tier_403(self):
        s, _ = _req(self.base, "GET",
                    "/v1/calibration?wearer=w-x&tag=pilot",
                    headers={"X-License": _license(Tier.DEVELOPER)})
        self.assertEqual(s, 403)


if __name__ == "__main__":
    unittest.main()
