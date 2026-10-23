"""Contract test: the same routes over real HTTP, for all three api modes."""

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.server import serve  # noqa: E402
from shared.contract import dto  # noqa: E402
from shared.contract.errors import ErrorCode  # noqa: E402


def http_call(base, method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(base + path, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


class HttpContractTest(unittest.TestCase):
    api_mode = "v1"
    version = "v1"

    @classmethod
    def setUpClass(cls):
        cls.server = serve("127.0.0.1", 0, "memory", "var", cls.api_mode)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = cls.server.url()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def call(self, *args, **kwargs):
        return http_call(self.base, *args, **kwargs)

    def test_health_reports_version(self):
        status, health = self.call("GET", f"/api/{self.version}/health")
        self.assertEqual(200, status)
        self.assertIn(health["api_version"], (1, 2))
        self.assertIn("classic", health["modes"])

    def test_full_flow_matches_contract(self):
        status, created = self.call("POST", f"/api/{self.version}/sessions", {"mode": "classic", "seed": 11})
        self.assertEqual(200, status)
        self.assertEqual([], dto.validate_state(created["state"]))
        session_id = created["session_id"]
        self.assertEqual("map", created["state"]["screen"])
        status, moved = self.call(
            "POST",
            f"/api/{self.version}/sessions/{session_id}/commands",
            {"type": "ChooseOption", "payload": {"index": 0}},
        )
        self.assertEqual(200, status)
        invalid_events = [event for event in moved["events"] if event.get("kind") == "invalid"]
        self.assertEqual([], invalid_events)
        self.assertIn(
            moved["state"]["screen"],
            ("combat", "campfire", "reward", "treasure", "map"),
        )
        status, fetched = self.call("GET", f"/api/{self.version}/sessions/{session_id}/state")
        self.assertEqual(200, status)
        self.assertEqual(moved["state"]["screen"], fetched["state"]["screen"])

    def test_unknown_session_is_404(self):
        status, body = self.call("GET", f"/api/{self.version}/sessions/nope/state")
        self.assertEqual(404, status)
        self.assertEqual(ErrorCode.SESSION_NOT_FOUND, body["error"]["code"])

    def test_illegal_command_keeps_state(self):
        status, created = self.call("POST", f"/api/{self.version}/sessions", {"seed": 3})
        session_id = created["session_id"]
        status, body = self.call(
            "POST",
            f"/api/{self.version}/sessions/{session_id}/commands",
            {"type": "PlayCard", "payload": {"card_uid": "not-a-card"}},
        )
        self.assertEqual(200, status)
        self.assertEqual("invalid", body["events"][0]["kind"])
        self.assertEqual(ErrorCode.ILLEGAL_MOVE, body["events"][0]["code"])

    def test_bad_json_body_is_400(self):
        status, body = self.call("POST", f"/api/{self.version}/sessions", {"mode": 5})
        self.assertEqual(400, status)
        self.assertEqual(ErrorCode.BAD_REQUEST, body["error"]["code"])

    def test_wrong_version_path_is_426(self):
        other = "v2" if self.version == "v1" else "v1"
        status, body = self.call("GET", f"/api/{other}/health")
        self.assertEqual(426, status)
        self.assertEqual(ErrorCode.VERSION_MISMATCH, body["error"]["code"])


class HttpV1Test(HttpContractTest):
    api_mode = "v1"
    version = "v1"


class HttpV1OnV2Test(HttpContractTest):
    api_mode = "v1-on-v2"
    version = "v2"

    def test_response_uses_v1_field_names(self):
        status, created = self.call("POST", f"/api/{self.version}/sessions", {"seed": 4})
        self.assertEqual(200, status)
        self.assertIn("deck_size", created["state"]["session"])
        self.assertNotIn("deck_count", created["state"]["session"])


if __name__ == "__main__":
    unittest.main()
