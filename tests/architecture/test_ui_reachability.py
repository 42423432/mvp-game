"""Every clickable option must land inside the window, at any option count."""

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

from backend.domain import game_state  # noqa: E402
from backend.service import projector  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.fake_transport import FakeTransport  # noqa: E402


def presenter_for(run, seed=5):
    presenter = RunPresenter(FakeTransport(states=[projector.project(run)]))
    presenter.start("classic", seed)
    return presenter


def inside(rect, width, height):
    return 0 <= rect.x and rect.right <= width and 0 <= rect.y and rect.bottom <= height


@unittest.skipUnless(HAVE_PYGAME, "pygame-ce not installed in .pylibs")
class OptionReachabilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pygame

        from legacy.pygameview import theme

        pygame.init()
        pygame.font.init()
        pygame.display.set_mode((theme.WIDTH, theme.HEIGHT))
        cls.pygame = pygame
        cls.theme = theme
        cls.surface = pygame.Surface((theme.WIDTH, theme.HEIGHT)).convert()

    @classmethod
    def tearDownClass(cls):
        from legacy.pygameview import theme

        theme.reset_caches()
        cls.pygame.quit()

    def render(self, run, seed=5):
        from legacy.pygameview import screens

        presenter = presenter_for(run, seed)
        layout = screens.choices(self.surface, presenter.view_model())
        return layout, presenter.view_model()

    def test_remove_card_stage_keeps_cancel_on_screen(self):
        run = game_state.new_run("reach", "classic", 5)
        run.screen = "shop"
        run.gold = 999
        run.pending = {"shop": {"cards": [], "relic": None, "removed": False, "stage": "remove"}}
        layout, view_model = self.render(run)
        self.assertTrue(layout.buttons)
        for rect, _action in layout.buttons:
            self.assertTrue(inside(rect, self.theme.WIDTH, self.theme.HEIGHT), f"button off screen: {rect}")
        cancel_index = len(view_model.choices)
        self.assertTrue(any(action == ("choice", cancel_index) for _, action in layout.buttons))

    def test_many_cards_are_paginated_onto_the_screen(self):
        run = game_state.new_run("reach2", "classic", 6)
        run.screen = "campfire"
        run.pending = {"campfire_stage": "upgrade"}
        run.deck = run.deck * 2
        layout, view_model = self.render(run, seed=6)
        self.assertGreater(len(view_model.choices), 6)
        for rect, _action in layout.buttons:
            self.assertTrue(inside(rect, self.theme.WIDTH, self.theme.HEIGHT), f"button off screen: {rect}")

    def test_enemy_row_avoids_the_orb_and_the_log(self):
        from backend.domain import combat as combatus, mapgen
        from legacy.pygameview import screens

        run = game_state.new_run("reach3", "classic", 9)
        run.pending = {"combat_kind": mapgen.BATTLE}
        run.screen = "combat"
        combatus.start_combat(run, ["slime", "archer", "spider"], [])
        presenter = presenter_for(run, seed=9)
        view_model = presenter.view_model()
        rects = screens.enemy_layout(view_model)
        self.assertEqual(3, len(rects))
        orb_right, log_left = 216, self.theme.LOG_RECT[0]
        for rect, _enemy in rects:
            self.assertGreaterEqual(rect.x, orb_right, "enemy overlaps the orb/pile column")
            self.assertLessEqual(rect.right, log_left, "enemy overlaps the log panel")


if __name__ == "__main__":
    unittest.main()
