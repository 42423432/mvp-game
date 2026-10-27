"""pygame save/continue integration: menu resumes slots, in-game S saves and quits."""

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, ".pylibs"))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

try:
    import pygame  # noqa: F401

    HAVE_PYGAME = True
except ModuleNotFoundError:
    HAVE_PYGAME = False


def make_presenter(base_dir):
    from backend.api.router import make_direct
    from backend.server import build_registry
    from frontend.presenter.run_presenter import RunPresenter
    from frontend.transport.inproc_transport import InprocTransport

    registry = build_registry("json", base_dir)
    return RunPresenter(InprocTransport(make_direct(registry, "v1"), api_path="v1"))


def slot(sid):
    return {
        "session_id": sid, "mode": "classic", "floor": 1,
        "hp": 64, "max_hp": 64, "gold": 0, "screen": "map", "saved_at": 1,
    }


@unittest.skipUnless(HAVE_PYGAME, "pygame-ce not installed in .pylibs")
class PygameSaveIntegrationTest(unittest.TestCase):
    def test_load_screen_shows_a_slot_for_a_saved_run(self):
        from legacy.pygameview import saveload
        from legacy.pygameview.app import PygameApp

        with tempfile.TemporaryDirectory() as base_dir:
            saveload.write_slot(base_dir, 0, slot("abc123"))
            app = PygameApp(make_presenter(base_dir), headless=True, base_dir=base_dir)
            app.menu_screen = "load"
            app.render_once(0.016)
            slot_actions = [action for _, action in app.layout.buttons if action[0] == "slot"]
            self.assertEqual([("slot", 0)], slot_actions)

    def test_continue_slot_resumes_the_run(self):
        from legacy.pygameview import saveload
        from legacy.pygameview.app import PygameApp

        with tempfile.TemporaryDirectory() as base_dir:
            first = make_presenter(base_dir)
            first.start("classic", 7)
            sid = first.session_id
            saveload.write_slot(base_dir, 1, slot(sid))

            app = PygameApp(make_presenter(base_dir), headless=True, base_dir=base_dir)
            self.assertTrue(app.in_menu)
            app.menu_screen = "load"
            app.render_once(0.016)
            slot_rect = next(rect for rect, action in app.layout.buttons if action == ("slot", 1))
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=slot_rect.center, button=1))
            self.assertFalse(app.in_menu)
            self.assertEqual(sid, app.presenter.session_id)

    def test_combat_screen_offers_a_save_and_quit_button(self):
        from backend.api.router import make_direct
        from backend.domain import combat as combatus, mapgen
        from backend.server import build_registry
        from frontend.presenter.run_presenter import RunPresenter
        from frontend.transport.inproc_transport import InprocTransport
        from legacy.pygameview.app import PygameApp

        with tempfile.TemporaryDirectory() as base_dir:
            registry = build_registry("json", base_dir)
            presenter = RunPresenter(InprocTransport(make_direct(registry, "v1"), api_path="v1"))
            presenter.start("classic", 21)
            session = registry.get(presenter.session_id)
            session.run.pending = {"combat_kind": mapgen.BATTLE}
            session.run.screen = "combat"
            combatus.start_combat(session.run, ["slime"], [])
            presenter.state = session.state()

            app = PygameApp(presenter, headless=True, base_dir=base_dir)
            app.render_once(0.016)
            actions = [action for _, action in app.layout.buttons]
            self.assertIn(("save_quit", None), actions)

            rect = next(rect for rect, action in app.layout.buttons if action == ("save_quit", None))
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
            self.assertTrue(app.saving)

    def test_save_and_quit_writes_a_slot_and_returns_to_menu(self):
        from legacy.pygameview import saveload
        from legacy.pygameview.app import PygameApp

        with tempfile.TemporaryDirectory() as base_dir:
            presenter = make_presenter(base_dir)
            presenter.start("classic", 7)
            app = PygameApp(presenter, headless=True, base_dir=base_dir)
            self.assertFalse(app.in_menu)

            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s, unicode="s"))
            self.assertTrue(app.saving)

            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1, unicode="1"))
            self.assertTrue(app.running)
            self.assertTrue(app.in_menu)
            self.assertEqual("main", app.menu_screen)
            self.assertFalse(app.saving)
            slots = saveload.load_slots(base_dir)
            self.assertEqual(presenter.session_id, slots[0]["session_id"])
            self.assertEqual(presenter.session_id, app.save_slots[0]["session_id"])


if __name__ == "__main__":
    unittest.main()
