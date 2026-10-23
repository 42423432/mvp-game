"""The same scripted play-through over HTTP and inproc must produce identical states.

This is the machine-checkable form of "front end and back end are separated".
"""

import json
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.api.router import make_direct  # noqa: E402
from backend.server import build_registry, serve  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.http_transport import HttpTransport  # noqa: E402
from frontend.transport.inproc_transport import InprocTransport  # noqa: E402


def snapshot(state: dict) -> str:
    """Session ids differ per run; everything else must match exactly."""
    clone = json.loads(json.dumps(state))
    session = clone.get("session") or {}
    session.pop("session_id", None)
    clone["session"] = session
    return json.dumps(clone, ensure_ascii=False, sort_keys=True)


def drive(port, seed: int = 21, steps: int = 90) -> list:
    presenter = RunPresenter(port)
    presenter.start("classic", seed)
    snaps = []
    for _ in range(steps):
        state = presenter.state
        snaps.append(snapshot(state))
        if state["screen"] in ("victory", "defeat"):
            break
        view_model = presenter.view_model()
        if state["screen"] == "combat":
            playable = [card for card in view_model.hand if card.playable]
            intent = intents.play_card(playable[0].index) if playable else intents.end_turn()
        else:
            intent = intents.choose_option(1)
        presenter.handle_intent(intent)
    return snaps


class TransportEquivalenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve("127.0.0.1", 0, "memory", "var", "v1")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = cls.server.url()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def test_http_and_inproc_agree(self):
        inproc = InprocTransport(make_direct(build_registry("memory", "var"), "v1"), api_path="v1")
        http = HttpTransport(self.base, api_path="v1")
        self.assertEqual(drive(inproc), drive(http))

    def test_transport_is_declared_consistently(self):
        inproc = InprocTransport(make_direct(build_registry("memory", "var"), "v1"), api_path="v1")
        self.assertTrue(inproc.name.startswith("inproc"))
        self.assertTrue(HttpTransport(self.base).name.startswith("http"))


if __name__ == "__main__":
    unittest.main()
