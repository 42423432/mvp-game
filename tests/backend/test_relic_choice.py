"""Elite fights hand out a relic choice, not a random gift: build decisions matter."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import cards as cardlib, combat as combatus, game_state, mapgen, relics  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def elite_victory(seed: int = 5):
    run = game_state.new_run("relic-test", "classic", seed)
    run.floor = 3
    run.pending = {"combat_kind": mapgen.ELITE, "node": {"kind": mapgen.ELITE, "floor": 3}}
    run.screen = "combat"
    combatus.start_combat(run, mapgen.encounter_for(run, mapgen.ELITE, run.floor), [])
    for enemy in run.combat.enemies:
        enemy.hp = 1
        enemy.block = 0
    for _ in range(8):
        if run.screen != "combat":
            break
        playable = [
            card for card in run.combat.hand
            if cardlib.cost_of(card.card_id, card.upgraded) <= run.combat.player.energy
        ]
        if playable:
            game_state.apply_command(run, cmdlib.play_card(playable[0].uid))
        else:
            game_state.apply_command(run, cmdlib.end_turn())
    return run


class RelicChoiceTest(unittest.TestCase):
    def test_elite_victory_opens_three_relic_choices(self):
        run = elite_victory()
        self.assertEqual("relic_reward", run.screen)
        options = run.pending.get("relic_choices") or []
        self.assertGreaterEqual(len(options), 2)
        self.assertLessEqual(len(options), 3)
        self.assertEqual(len(set(options)), len(options), "options must not repeat")

    def test_relic_options_exclude_owned_relics(self):
        run = elite_victory()
        owned = set(run.relics)
        self.assertTrue(owned.isdisjoint(run.pending["relic_choices"]))

    def test_picking_a_relic_adds_it_and_moves_to_card_reward(self):
        run = elite_victory()
        target = run.pending["relic_choices"][0]
        before = len(run.relics)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertIn(target, run.relics)
        self.assertEqual(before + 1, len(run.relics))
        self.assertEqual("reward", run.screen)
        self.assertTrue(run.pending.get("reward_cards"))

    def test_skipping_keeps_relics_but_still_offers_cards(self):
        run = elite_victory()
        before = list(run.relics)
        skip_index = len(run.pending["relic_choices"])
        game_state.apply_command(run, cmdlib.choose_option(skip_index))
        self.assertEqual(before, run.relics)
        self.assertEqual("reward", run.screen)

    def test_out_of_range_choice_is_rejected(self):
        run = elite_victory()
        before = list(run.relics)
        events = game_state.apply_command(run, cmdlib.choose_option(99))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(before, run.relics)
        self.assertEqual("relic_reward", run.screen)

    def test_leather_armor_still_raises_max_hp_when_chosen(self):
        run = elite_victory()
        run.relics = [relics.BURNING_BLOOD]
        run.pending = {"relic_choices": [relics.LEATHER_ARMOR]}
        max_before = run.max_hp
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertIn(relics.LEATHER_ARMOR, run.relics)
        self.assertEqual(max_before + 10, run.max_hp)


if __name__ == "__main__":
    unittest.main()
