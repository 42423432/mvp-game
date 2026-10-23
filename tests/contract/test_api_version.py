"""Contract compatibility: v1 frontend on a v2 backend, with and without a compat layer."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.api.router import make_direct  # noqa: E402
from backend.server import build_registry  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.adapters.v2_adapter import V2Adapter  # noqa: E402
from frontend.transport.inproc_transport import InprocTransport  # noqa: E402
from shared.contract import dto  # noqa: E402
from shared.contract.api_version import API_VERSION  # noqa: E402
from shared.contract.errors import ContractError, ErrorCode  # noqa: E402


def port(api_mode: str, api_path: str):
    return InprocTransport(make_direct(build_registry("memory", "var"), api_mode), api_path=api_path)


class V1OnV2Test(unittest.TestCase):
    def test_compat_shell_serves_v1_shape_over_v2_implementation(self):
        transport = port("v1-on-v2", "v2")
        created = transport.new_session("classic", 5)
        self.assertEqual(API_VERSION, created["api_version"])
        self.assertEqual([], dto.validate_state(created["state"]))
        self.assertIn("deck_size", created["state"]["session"])
        self.assertNotIn("deck_count", created["state"]["session"])

    def test_v1_frontend_plays_a_run_against_v2_backend(self):
        presenter = RunPresenter(port("v1-on-v2", "v2"))
        presenter.start("classic", 5)
        self.assertEqual("map", presenter.state["screen"])
        presenter.handle_intent(intents.choose_option(1))
        self.assertIn(presenter.state["screen"], ("combat", "campfire", "map", "reward"))


class V2AdapterTest(unittest.TestCase):
    def test_adapter_absorbs_renamed_fields(self):
        raw = port("v2", "v2")
        created = raw.new_session("classic", 5)
        self.assertIn("deck_count", created["state"]["session"])
        adapted = V2Adapter(raw)
        response = adapted.new_session("classic", 5)
        self.assertEqual([], dto.validate_state(response["state"]))
        self.assertIn("deck_size", response["state"]["session"])

    def test_adapter_reports_both_versions(self):
        adapted = V2Adapter(port("v2", "v2"))
        health = adapted.ping()
        self.assertEqual(API_VERSION, health["api_version"])
        self.assertEqual(2, health["backend_api_version"])

    def test_v1_client_without_adapter_is_told_about_the_version_change(self):
        presenter = RunPresenter(port("v2", "v2"))
        with self.assertRaises(ContractError) as caught:
            presenter.start("classic", 5)
        self.assertEqual(ErrorCode.VERSION_MISMATCH, caught.exception.code)

    def test_adapter_plays_a_run(self):
        presenter = RunPresenter(V2Adapter(port("v2", "v2")))
        presenter.start("classic", 6)
        presenter.handle_intent(intents.choose_option(1))
        self.assertIn(presenter.state["screen"], ("combat", "campfire", "map", "reward"))


if __name__ == "__main__":
    unittest.main()
