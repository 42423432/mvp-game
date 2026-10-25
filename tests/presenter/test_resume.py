"""Presenter resume: reload a persisted run through the existing state() port."""

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.api.router import make_direct  # noqa: E402
from backend.server import build_registry  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.inproc_transport import InprocTransport  # noqa: E402
from shared.contract.errors import ContractError  # noqa: E402


def make_presenter(base_dir: str) -> RunPresenter:
    """A fresh presenter wired to a fresh registry, sharing one json store dir (simulates a restart)."""
    registry = build_registry("json", base_dir)
    return RunPresenter(InprocTransport(make_direct(registry, "v1"), api_path="v1"))


class ResumeTest(unittest.TestCase):
    def test_resume_restores_a_persisted_run(self):
        with tempfile.TemporaryDirectory() as base_dir:
            first = make_presenter(base_dir)
            first.start("classic", 7)
            first.handle_intent(intents.choose_option(1))
            session_id = first.session_id
            snapshot = dict(first.state)

            second = make_presenter(base_dir)
            second.resume(session_id)

            self.assertEqual(session_id, second.session_id)
            self.assertEqual(snapshot, second.state)

    def test_resume_unknown_session_raises(self):
        with tempfile.TemporaryDirectory() as base_dir:
            presenter = make_presenter(base_dir)
            with self.assertRaises(ContractError):
                presenter.resume("does-not-exist")


if __name__ == "__main__":
    unittest.main()
