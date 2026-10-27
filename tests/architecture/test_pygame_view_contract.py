"""pygame view contract: one frame renders from a ViewModel alone, with no presenter internals."""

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

from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.presenter.view_models import ChoiceView, EnemyView, HandCard, LogLine, ViewModel  # noqa: E402


def sample_view_model(screen="combat") -> ViewModel:
    return ViewModel(
        screen=screen,
        title="战斗",
        subtitle="classic · 第 1/5 层 · 种子 7",
        hp=62,
        max_hp=78,
        gold=15,
        energy_label="3/3",
        block=5,
        statuses="力量2",
        relics=[("燃烧之血", "战斗胜利后回复 6 点生命")],
        hand=[
            HandCard(1, "c1", "打击", 1, "造成 6 点伤害。", "攻击", True, True),
            HandCard(2, "c2", "防御", 1, "获得 5 点格挡。", "技能", True, False),
        ],
        enemies=[EnemyView(1, "e0", "史莱姆", 12, 18, 4, "攻击 6", "易伤2", True)],
        choices=[ChoiceView(1, "战斗", "普通战斗")],
        log=[LogLine("打出 打击", "good"), LogLine("史莱姆 受到 6 点伤害", "good")],
        piles={"draw": 5, "discard": 2, "exhaust": 0},
        hud={"input_mode": "keyboard", "target": 1},
        deck_size=10,
        target_prompt="目标：史莱姆（t 切换目标）",
    )


@unittest.skipUnless(HAVE_PYGAME, "pygame-ce not installed in .pylibs")
class PygameViewContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pygame

        pygame.init()
        pygame.font.init()
        cls.pygame = pygame
        cls.surface = pygame.display.set_mode((1280, 760))

    @classmethod
    def tearDownClass(cls):
        from legacy.pygameview import theme

        theme.reset_caches()
        cls.pygame.quit()

    def test_combat_screen_draws_and_returns_hit_areas(self):
        from legacy.pygameview import screens

        surface = self.pygame.Surface((1280, 760)).convert()
        layout = screens.combat(surface, sample_view_model(), hovered_index=1, dragging_index=None, flash_ids=set())
        self.assertEqual(2, len(layout.cards))
        self.assertEqual(1, len(layout.enemies))
        self.assertTrue(any(action[0] == "end_turn" for _, action in layout.buttons))

    def test_choice_screen_draws_and_returns_buttons(self):
        from legacy.pygameview import screens

        surface = self.pygame.Surface((1280, 760)).convert()
        layout = screens.choices(surface, sample_view_model("map"))
        self.assertEqual(1, len(layout.buttons))
        self.assertEqual(("choice", 1), layout.buttons[0][1])

    def test_playing_a_card_spawns_a_flying_card(self):
        from backend.api.router import make_direct
        from backend.domain import combat as combatus, mapgen
        from backend.server import build_registry
        from frontend.transport.inproc_transport import InprocTransport
        from legacy.pygameview.app import PygameApp

        registry = build_registry("memory", "var")
        presenter = RunPresenter(InprocTransport(make_direct(registry, "v1"), api_path="v1"))
        presenter.start("classic", 11)
        session = registry.get(presenter.session_id)
        session.run.pending = {"combat_kind": mapgen.BATTLE}
        session.run.screen = "combat"
        combatus.start_combat(session.run, mapgen.encounter_for(session.run, mapgen.BATTLE, session.run.floor), [])
        presenter.state = session.state()

        app = PygameApp(presenter, headless=True)
        app.render_once(0.016)
        app.render_once(0.016)
        playable = [card for card in presenter.view_model().hand if card.playable]
        self.assertTrue(playable, "expected a playable card on turn 1")
        presenter.handle_intent(intents.play_card(playable[0].index))
        app.render_once(0.016)
        self.assertTrue(app.flying, "playing a card should launch the flying-card animation")

    def test_app_renders_a_frame_from_the_presenter(self):
        from frontend.port import build_port
        from legacy.pygameview.app import PygameApp

        presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
        presenter.start("classic", 7)
        app = PygameApp(presenter, headless=True)
        app.render_once(0.016)
        self.assertIsNotNone(app.layout)


if __name__ == "__main__":
    unittest.main()
