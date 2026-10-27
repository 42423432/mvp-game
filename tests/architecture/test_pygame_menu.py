"""Start-screen (menu) contract: a layered menu - main -> choose -> new game / load save."""

import os
import sys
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


def unstarted_app():
    """A pygame app whose presenter has not begun a run yet - the menu case."""
    from frontend.port import build_port
    from frontend.presenter.run_presenter import RunPresenter
    from legacy.pygameview.app import PygameApp

    presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
    return PygameApp(presenter, headless=True)


@unittest.skipUnless(HAVE_PYGAME, "pygame-ce not installed in .pylibs")
class MenuScreenTest(unittest.TestCase):
    def _click(self, app, action):
        app.render_once(0.016)
        rect = next(rect for rect, a in app.layout.buttons if a == action)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))

    def test_unstarted_presenter_shows_main_menu(self):
        app = unstarted_app()
        self.assertTrue(app.in_menu)
        self.assertEqual("main", app.menu_screen)

    def test_started_presenter_skips_menu(self):
        from frontend.port import build_port
        from frontend.presenter.run_presenter import RunPresenter
        from legacy.pygameview.app import PygameApp

        presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
        presenter.start("classic", 7)
        app = PygameApp(presenter, headless=True)
        self.assertFalse(app.in_menu)

    def test_main_menu_offers_start_and_quit(self):
        app = unstarted_app()
        app.render_once(0.016)
        actions = [action for _, action in app.layout.buttons]
        self.assertIn(("menu", "select"), actions)
        self.assertIn(("quit", None), actions)

    def test_start_opens_select_screen(self):
        app = unstarted_app()
        self._click(app, ("menu", "select"))
        self.assertEqual("select", app.menu_screen)
        app.render_once(0.016)
        actions = [action for _, action in app.layout.buttons]
        self.assertIn(("menu", "newgame"), actions)
        self.assertIn(("menu", "load"), actions)

    def test_new_game_opens_mode_picker(self):
        app = unstarted_app()
        self._click(app, ("menu", "select"))
        self._click(app, ("menu", "newgame"))
        app.render_once(0.016)
        mode_keys = {value for _, (kind, value) in app.layout.buttons if kind == "mode"}
        self.assertEqual({"classic", "daily", "endless"}, mode_keys)
        self.assertIn(("start", None), [action for _, action in app.layout.buttons])

    def test_start_button_starts_the_run(self):
        app = unstarted_app()
        self._click(app, ("menu", "select"))
        self._click(app, ("menu", "newgame"))
        self._click(app, ("start", None))
        self.assertFalse(app.in_menu)
        self.assertIsNotNone(app.presenter.session_id)

    def test_esc_goes_back_then_quits_at_main(self):
        app = unstarted_app()
        app.menu_screen = "select"
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode=""))
        self.assertEqual("main", app.menu_screen)
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode=""))
        self.assertFalse(app.running)


if __name__ == "__main__":
    unittest.main()
