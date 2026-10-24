"""Potions: limited slots, combat-only use, and each effect doing exactly what it says."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import combat as combatus, game_state, mapgen, potions  # noqa: E402
from shared.contract import commands as cmdlib, dto  # noqa: E402


def combat_run(potions_in_slot=None, seed=5, enemies=("thug",)):
    run = game_state.new_run("pot", "classic", seed)
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    combatus.start_combat(run, list(enemies), [])
    run.potions = list(potions_in_slot if potions_in_slot is not None else [])
    return run


class PotionBasicsTest(unittest.TestCase):
    def test_a_new_run_starts_with_one_potion(self):
        run = game_state.new_run("pot", "classic", 3)
        self.assertEqual(1, len(run.potions))
        self.assertIn(run.potions[0], potions.POTION_IDS)

    def test_potions_survive_a_state_round_trip(self):
        from backend.domain.run_state import RunState

        run = game_state.new_run("pot", "classic", 3)
        clone = RunState.from_dict(run.to_dict())
        self.assertEqual(run.potions, clone.potions)

    def test_heal_potion_restores_hp_and_is_consumed(self):
        run = combat_run(["heal"])
        run.hp = 40
        events = game_state.apply_command(run, cmdlib.use_potion(0))
        self.assertEqual(60, run.hp)
        self.assertEqual([], run.potions)
        self.assertTrue(any(event.get("kind") == "potion_used" for event in events))

    def test_strength_potion_buffs_this_combat(self):
        run = combat_run(["strength"])
        game_state.apply_command(run, cmdlib.use_potion(0))
        self.assertEqual(2, run.combat.player.statuses.get("strength"))

    def test_fire_potion_damages_the_chosen_enemy(self):
        run = combat_run(["fire"], enemies=("slime", "archer"))
        target = run.combat.enemies[1]
        before = [enemy.hp for enemy in run.combat.enemies]
        game_state.apply_command(run, cmdlib.use_potion(0, target.eid))
        after = [enemy.hp for enemy in run.combat.enemies]
        self.assertEqual(before[0], after[0], "first enemy untouched")
        self.assertLess(after[1], before[1])

    def test_guard_potion_grants_block(self):
        run = combat_run(["guard"])
        game_state.apply_command(run, cmdlib.use_potion(0))
        self.assertEqual(12, run.combat.player.block)


class PotionGuardsTest(unittest.TestCase):
    def test_cannot_use_a_potion_outside_combat(self):
        run = game_state.new_run("pot", "classic", 4)
        run.potions = ["heal"]
        events = game_state.apply_command(run, cmdlib.use_potion(0))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(["heal"], run.potions)

    def test_out_of_range_slot_is_rejected(self):
        run = combat_run(["heal"])
        events = game_state.apply_command(run, cmdlib.use_potion(5))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(["heal"], run.potions)

    def test_contract_rejects_negative_slot(self):
        from shared.contract.errors import ContractError

        with self.assertRaises(ContractError):
            cmdlib.validate({"type": "UsePotion", "payload": {"index": -1}})

    def test_slots_are_capped(self):
        run = game_state.new_run("pot", "classic", 6)
        run.floor = 2
        run.gold = 500
        run.screen = "shop"
        from backend.domain import shop as shoplib

        run.pending = {"shop": {"cards": [], "relic": None, "potion": "heal", "removed": True, "stage": "menu"}}
        run.potions = ["heal"] * potions.MAX_SLOTS
        items = shoplib.offers(run.pending["shop"], run.gold, run.deck, run.potions)
        potion_slot = next(index for index, item in enumerate(items) if item["slot"] == "potion")
        self.assertFalse(items[potion_slot]["enabled"], "full slots must block buying")

    def test_buying_a_potion_spends_gold_and_fills_a_slot(self):
        run = game_state.new_run("pot", "classic", 7)
        run.floor = 2
        run.gold = 200
        run.screen = "shop"
        run.potions = []
        run.pending = {"shop": {"cards": [], "relic": None, "potion": "fire", "removed": True, "stage": "menu"}}
        from backend.domain import shop as shoplib

        items = shoplib.offers(run.pending["shop"], run.gold, run.deck, run.potions)
        potion_slot = next(index for index, item in enumerate(items) if item["slot"] == "potion")
        price = items[potion_slot]["price"]
        gold_before = run.gold
        game_state.apply_command(run, cmdlib.choose_option(potion_slot))
        self.assertEqual(gold_before - price, run.gold)
        self.assertEqual(["fire"], run.potions)


class PotionContractTest(unittest.TestCase):
    def test_session_dto_carries_potions(self):
        from backend.service import projector

        run = game_state.new_run("pot", "classic", 8)
        state = projector.project(run)
        self.assertEqual([], dto.validate_state(state))
        self.assertEqual(1, len(state["session"]["potions"]))
        self.assertIn("name", state["session"]["potions"][0])


if __name__ == "__main__":
    unittest.main()
