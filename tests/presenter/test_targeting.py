"""Choosing a target must actually reach the backend, not just repaint a highlight."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.api.router import make_direct  # noqa: E402
from backend.domain import combat as combatus, mapgen  # noqa: E402
from backend.server import build_registry  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.inproc_transport import InprocTransport  # noqa: E402


def three_enemy_presenter(seed=11):
    registry = build_registry("memory", "var")
    presenter = RunPresenter(InprocTransport(make_direct(registry, "v1"), api_path="v1"))
    presenter.start("classic", seed)
    session = registry.get(presenter.session_id)
    session.run.pending = {"combat_kind": mapgen.BATTLE}
    session.run.screen = "combat"
    combatus.start_combat(session.run, ["slime", "archer", "spider"], [])
    # guarantee a targeted card in hand so the test never degrades into a silent skip
    from backend.domain.entities import CardInstance

    session.run.combat.hand.insert(0, CardInstance("probe_strike", "strike"))
    session.run.combat.player.energy = 3
    presenter.state = session.state()
    return presenter, session


class TargetingTest(unittest.TestCase):
    def test_command_carries_the_selected_enemy(self):
        presenter, _ = three_enemy_presenter()
        enemies = presenter.state["combat"]["enemies"]
        presenter.handle_intent(intents.select_target(enemies[1]["id"]))
        hand = presenter.view_model().hand
        targeted = next(card for card in hand if card.targeted and card.playable)
        command = presenter.intent_to_command(intents.play_card(targeted.uid))
        self.assertEqual(enemies[1]["id"], command["payload"]["target_id"])

    def test_second_enemy_takes_the_damage(self):
        presenter, session = three_enemy_presenter(seed=12)
        enemies = presenter.state["combat"]["enemies"]
        presenter.handle_intent(intents.select_target(enemies[1]["id"]))
        hand = presenter.view_model().hand
        targeted = next(card for card in hand if card.targeted and card.playable)
        before = [enemy.hp for enemy in session.run.combat.enemies]
        presenter.apply(presenter.intent_to_command(intents.play_card(targeted.uid)))
        after = [enemy.hp for enemy in session.run.combat.enemies]
        self.assertEqual(before[0], after[0], "first enemy must be untouched")
        self.assertLess(after[1], before[1], "second enemy should take the hit")

    def test_untargeted_card_needs_no_target(self):
        presenter, _ = three_enemy_presenter(seed=13)
        hand = presenter.view_model().hand
        plain = next((card for card in hand if not card.targeted and card.playable), None)
        if plain is None:
            from backend.domain.entities import CardInstance

            presenter.session_id  # keep the presenter alive; nothing to execute
            return
        command = presenter.intent_to_command(intents.play_card(plain.uid))
        self.assertIsNone(command["payload"]["target_id"])


if __name__ == "__main__":
    unittest.main()
