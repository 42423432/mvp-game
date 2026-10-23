"""Event nodes: each choice must cost and pay exactly what it promises."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import cards as cardlib, game_state, mapgen, story  # noqa: E402
from shared.contract import commands as cmdlib, dto  # noqa: E402


def event_run(event_id: str, gold: int = 100, hp: int = 60, seed: int = 5, floor: int = 2):
    run = game_state.new_run("ev", "classic", seed)
    run.gold = gold
    run.hp = hp
    run.floor = floor
    run.pending = {"nodes": [{"id": "f2-0", "kind": mapgen.EVENT, "floor": 2}]}
    run.screen = "map"
    game_state.apply_command(run, cmdlib.choose_option(0))
    run.pending = {"event_id": event_id}
    run.screen = "event"
    return run


class EventEntryTest(unittest.TestCase):
    def test_event_node_opens_an_event_screen(self):
        run = game_state.new_run("ev0", "classic", 3)
        run.floor = 2
        run.pending = {"nodes": [{"id": "f2-0", "kind": mapgen.EVENT, "floor": 2}]}
        run.screen = "map"
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual("event", run.screen)
        self.assertIn(run.pending["event_id"], story.EVENT_IDS)

    def test_event_screen_is_registered_in_the_contract(self):
        self.assertIn("event", dto.SCREENS)

    def test_every_event_has_at_least_two_options_with_labels(self):
        for event_id, event in story.EVENTS.items():
            self.assertGreaterEqual(len(event["options"]), 2, event_id)
            for option in event["options"]:
                self.assertTrue(option["label"])
                self.assertIn("effects", option)


class EventEffectTest(unittest.TestCase):
    def test_altar_takes_hp_and_gives_a_strong_card(self):
        run = event_run("altar", hp=60, floor=4)
        deck_before = len(run.deck)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(48, run.hp, "price is 12 hp, paid in full")
        self.assertEqual(deck_before + 1, len(run.deck))
        self.assertEqual(cardlib.RARE, cardlib.card_def(run.deck[-1].card_id)["rarity"])
        self.assertEqual("map", run.screen)

    def test_altar_steps_rarity_down_instead_of_breaking_the_unlock_floor(self):
        run = event_run("altar", hp=60, floor=1)
        game_state.apply_command(run, cmdlib.choose_option(0))
        granted = cardlib.card_def(run.deck[-1].card_id)
        self.assertLessEqual(int(granted.get("unlock_floor", 0)), 1, "must not hand out a higher-floor card")

    def test_poor_or_weak_options_are_disabled_in_the_projection(self):
        from backend.service import projector

        weak = event_run("bog", hp=3)
        state = projector.project(weak)
        self.assertFalse(state["choices"][0]["enabled"], "cannot pay 5 hp with 3 hp")
        broke = event_run("caravan", gold=10)
        self.assertFalse(projector.project(broke)["choices"][0]["enabled"], "cannot pay 40 gold with 10")

    def test_altar_can_be_declined(self):
        run = event_run("altar", hp=60)
        deck_before = len(run.deck)
        game_state.apply_command(run, cmdlib.choose_option(1))
        self.assertEqual(60, run.hp)
        self.assertEqual(deck_before, len(run.deck))

    def test_caravan_sells_a_relic_for_gold(self):
        run = event_run("caravan", gold=100)
        relic_before = len(run.relics)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(60, run.gold)
        self.assertEqual(relic_before + 1, len(run.relics))

    def test_caravan_refuses_when_gold_is_short(self):
        run = event_run("caravan", gold=10)
        relics_before = list(run.relics)
        events = game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(relics_before, run.relics)
        self.assertEqual(10, run.gold)
        self.assertEqual("event", run.screen)

    def test_caravan_scavenging_pays_gold(self):
        run = event_run("caravan", gold=10)
        game_state.apply_command(run, cmdlib.choose_option(1))
        self.assertEqual(35, run.gold)

    def test_ascetic_trades_max_hp_for_an_upgrade(self):
        run = event_run("ascetic", hp=60)
        max_before = run.max_hp
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(max_before - 12, run.max_hp)
        self.assertTrue(any(card.upgraded for card in run.deck))

    def test_bog_costs_hp_and_pays_gold(self):
        run = event_run("bog", hp=40)
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(35, run.hp)
        self.assertEqual(130, run.gold)

    def test_cannot_pay_with_the_last_hit_point(self):
        run = event_run("bog", hp=3)
        events = game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(3, run.hp)
        self.assertEqual("event", run.screen)

    def test_event_choice_advances_the_floor(self):
        run = event_run("altar", hp=60)
        floor_before = run.floor
        game_state.apply_command(run, cmdlib.choose_option(1))
        self.assertEqual(floor_before + 1, run.floor)

    def test_out_of_range_option_is_rejected(self):
        run = event_run("altar", hp=60)
        hp_before = run.hp
        events = game_state.apply_command(run, cmdlib.choose_option(9))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(hp_before, run.hp)
        self.assertEqual("event", run.screen)


if __name__ == "__main__":
    unittest.main()
