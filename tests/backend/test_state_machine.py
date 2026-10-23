"""Screen transitions: map -> combat -> reward -> next floor, plus campfire, defeat and victory."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.domain import cards as cardlib  # noqa: E402
from shared.contract import dto  # noqa: E402
from backend.domain import game_state, mapgen, modes  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def fresh_run(mode="classic", seed=1):
    return game_state.new_run("sm", mode, seed)


def enter_combat(run, kind=None):
    """Force a combat screen without depending on the random node roll."""
    kind = kind or mapgen.BATTLE
    run.pending = {"combat_kind": kind, "node": {"kind": kind, "floor": run.floor}}
    run.screen = "combat"
    from backend.domain import combat as combatus

    combatus.start_combat(run, mapgen.encounter_for(run, kind, run.floor), [])
    return run


def kill_all(run):
    for enemy in run.combat.enemies:
        enemy.hp = 1
        enemy.block = 0


def hit_once(run):
    from backend.domain import combat as combatus

    playable = [
        card for card in run.combat.hand
        if cardlib.cost_of(card.card_id, card.upgraded) <= run.combat.player.energy
    ]
    if not playable:
        return []
    return game_state.apply_command(run, cmdlib.play_card(playable[0].uid))


def finish_combat(run, attempts: int = 8):
    """Finish a rigged fight: keep playing the first affordable card until the screen moves on."""
    for _ in range(attempts):
        if run.screen != "combat":
            return
        hit_once(run)
        if run.screen == "combat" and run.combat is not None:
            playable = [
                card for card in run.combat.hand
                if cardlib.cost_of(card.card_id, card.upgraded) <= run.combat.player.energy
            ]
            if not playable:
                game_state.apply_command(run, cmdlib.end_turn())


class TransitionTest(unittest.TestCase):
    def test_new_run_starts_on_the_map(self):
        run = fresh_run()
        self.assertEqual("map", run.screen)
        self.assertTrue(run.pending["nodes"])
        self.assertEqual([], run.pending["nodes"][0:0])

    def test_choosing_a_node_reaches_a_real_screen(self):
        run = fresh_run(seed=3)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertIn(run.screen, dto.SCREENS)

    def test_combat_win_opens_reward_screen(self):
        run = fresh_run(seed=4)
        enter_combat(run)
        kill_all(run)
        finish_combat(run)
        self.assertIn(run.screen, ("reward", "victory"))
        if run.screen == "reward":
            self.assertEqual(3, len(run.pending["reward_cards"]))

    def test_taking_a_reward_advances_the_floor(self):
        run = fresh_run(seed=4)
        enter_combat(run)
        kill_all(run)
        finish_combat(run)
        floor_before = run.floor
        deck_before = len(run.deck)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(floor_before + 1, run.floor)
        self.assertEqual(deck_before + 1, len(run.deck))
        self.assertEqual("map", run.screen)

    def test_skipping_a_reward_advances_without_a_card(self):
        run = fresh_run(seed=4)
        enter_combat(run)
        kill_all(run)
        finish_combat(run)
        if run.screen != "reward":
            self.skipTest("boss floor")
        deck_before = len(run.deck)
        game_state.apply_command(run, cmdlib.choose_option(3))
        self.assertEqual(deck_before, len(run.deck))
        self.assertEqual("map", run.screen)

    def test_campfire_rest_heals_and_upgrade_upgrades(self):
        run = fresh_run(seed=6)
        run.hp = 30
        run.screen = "campfire"
        run.pending = {"campfire_stage": "menu"}
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertGreater(run.hp, 30)

        run2 = fresh_run(seed=6)
        run2.screen = "campfire"
        run2.pending = {"campfire_stage": "menu"}
        game_state.apply_command(run2, cmdlib.choose_option(1))
        self.assertEqual("campfire", run2.screen)
        game_state.apply_command(run2, cmdlib.choose_option(0))
        self.assertTrue(any(card.upgraded for card in run2.deck))

    def test_defeat_ends_the_run(self):
        run = fresh_run(seed=7)
        enter_combat(run)
        run.hp = 1
        run.combat.player.block = 0
        from backend.domain import combat as combatus

        combatus.end_turn(run)
        if run.hp <= 0:
            game_state.apply_command(run, cmdlib.choose_option(0))
            self.assertIn(run.screen, ("defeat", "combat"))
        else:
            self.skipTest("enemy did not attack this turn")

    def test_boss_win_on_last_floor_is_victory(self):
        run = fresh_run(seed=8)
        run.floor = run.floors_total
        enter_combat(run, mapgen.BOSS)
        kill_all(run)
        finish_combat(run)
        self.assertEqual("victory", run.screen)
        self.assertEqual("victory", run.outcome)

    def test_endless_extends_floors_after_each_boss(self):
        run = fresh_run(mode="endless", seed=9)
        before = run.floors_total
        run.floor = before
        enter_combat(run, mapgen.BOSS)
        kill_all(run)
        finish_combat(run)
        self.assertEqual(before + 5, run.floors_total)

    def test_daily_seed_is_reproducible_within_the_day(self):
        first = fresh_run(mode="daily", seed=None)
        second = fresh_run(mode="daily", seed=None)
        self.assertEqual(first.seed, second.seed)
        self.assertEqual(first.pending["nodes"], second.pending["nodes"])

    def test_unknown_choice_index_is_rejected(self):
        run = fresh_run(seed=10)
        snapshot = {key: value for key, value in run.to_dict().items() if key != "events"}
        events = game_state.apply_command(run, cmdlib.choose_option(99))
        self.assertEqual("invalid", events[0]["kind"])
        self.assertEqual(snapshot, {key: value for key, value in run.to_dict().items() if key != "events"})


if __name__ == "__main__":
    unittest.main()
