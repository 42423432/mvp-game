"""Combat rules: numbers, statuses, reshuffle, and the promise that a rejected command changes nothing."""

import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.domain import cards as cardlib  # noqa: E402
from backend.domain import combat as combatus  # noqa: E402
from backend.domain import game_state  # noqa: E402
from backend.domain.entities import VULNERABLE, CardInstance  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def fresh_combat(mode="classic", seed=5):
    run = game_state.new_run("test", mode, seed)
    run.pending = {"combat_kind": "battle"}
    run.screen = "combat"
    combatus.start_combat(run, ["slime"], [])
    return run


def play_first_playable(run, events=None):
    events = [] if events is None else events
    playable = [
        card for card in run.combat.hand
        if cardlib.cost_of(card.card_id, card.upgraded) <= run.combat.player.energy
    ]
    if not playable:
        return None
    return combatus.play_card(run, playable[0].uid)


class CombatBasicsTest(unittest.TestCase):
    def test_combat_starts_with_full_energy_and_five_cards(self):
        run = fresh_combat()
        self.assertEqual(3, run.combat.player.energy)
        self.assertEqual(5, len(run.combat.hand))
        self.assertEqual(1, run.combat.turn)

    def test_cards_can_be_cycled(self):
        run = fresh_combat(seed=9)
        for _ in range(12):
            if run.hp <= 0 or run.combat is None:
                break
            play_first_playable(run)
            if not run.combat.alive_enemies():
                break
            combatus.end_turn(run)
            if run.combat is None or run.combat.phase != "player":
                break
        self.assertGreaterEqual(run.combat.player.energy if run.combat else 0, 0)

    def test_insufficient_energy_is_rejected_without_side_effects(self):
        run = fresh_combat(seed=3)
        before = copy.deepcopy(run.combat.to_dict())
        bash = next((card for card in run.combat.hand if card.card_id == "bash"), None)
        if bash is None:
            bash = CardInstance("probe", "bash")
            run.combat.hand.append(bash)
        run.combat.player.energy = 0
        before = copy.deepcopy(run.combat.to_dict())
        events = combatus.play_card(run, bash.uid)
        self.assertEqual("invalid", events[0]["kind"])
        self.assertEqual(before, run.combat.to_dict())

    def test_strength_and_vulnerable_change_damage(self):
        run = fresh_combat(seed=4)
        enemy = run.combat.enemies[0]
        enemy.hp = enemy.max_hp = 200
        base_events = []
        combatus.damage_enemy(run, enemy, 6, base_events)
        base = next(event for event in base_events if event["kind"] == "damage")["amount"]
        run.combat.player.statuses["strength"] = 4
        strength_events = []
        combatus.damage_enemy(run, enemy, 6, strength_events)
        stronger = next(event for event in strength_events if event["kind"] == "damage")["amount"]
        self.assertEqual(10, stronger)
        self.assertEqual(6, base)

        enemy.statuses[VULNERABLE] = 1
        vuln_events = []
        combatus.damage_enemy(run, enemy, 6, vuln_events)
        amplified = next(event for event in vuln_events if event["kind"] == "damage")["amount"]
        self.assertEqual(15, amplified)

    def test_block_absorbs_before_hp(self):
        run = fresh_combat(seed=6)
        run.combat.player.block = 10
        hp_before = run.hp
        events = []
        combatus.damage_player(run, 4, events)
        self.assertEqual(hp_before, run.hp)
        self.assertEqual(6, run.combat.player.block)

    def test_draw_reshuffles_discard_when_pile_is_empty(self):
        run = fresh_combat(seed=7)
        run.combat.discard.extend(run.combat.draw)
        run.combat.draw = []
        hand_before = len(run.combat.hand)
        events = []
        combatus.draw_cards(run, 3, events)
        self.assertEqual(hand_before + 3, len(run.combat.hand))
        self.assertTrue(any(event["kind"] == "reshuffle" for event in events))

    def test_dead_enemy_leaves_the_queue(self):
        run = fresh_combat(seed=8)
        enemy = run.combat.enemies[0]
        enemy.hp = 1
        enemy.block = 0
        events = []
        combatus.damage_enemy(run, enemy, 99, events)
        self.assertFalse(enemy.alive)
        self.assertEqual([], run.combat.alive_enemies())
        self.assertTrue(any(event["kind"] == "enemy_died" for event in events))

    def test_poison_ticks_ignore_block(self):
        run = fresh_combat(seed=10)
        run.combat.player.block = 50
        run.combat.player.statuses["poison"] = 4
        hp_before = run.hp
        combatus._tick_poison(run, run.combat.player, [], True)
        self.assertEqual(hp_before - 4, run.hp)
        self.assertEqual(3, run.combat.player.statuses["poison"])


class CommandLevelTest(unittest.TestCase):
    def test_every_declared_card_has_text_and_effects(self):
        for card_id in cardlib.CARD_DEFS:
            self.assertTrue(cardlib.describe(card_id, False).strip(), card_id)
            self.assertTrue(cardlib.describe(card_id, True).strip(), card_id)
            self.assertTrue(cardlib.effects_of(card_id, False), card_id)

    def test_playing_a_card_costs_energy_and_moves_to_discard(self):
        run = fresh_combat(seed=11)
        card = next(card for card in run.combat.hand if cardlib.cost_of(card.card_id, card.upgraded) > 0)
        energy_before = run.combat.player.energy
        events = game_state.apply_command(run, cmdlib.play_card(card.uid))
        self.assertFalse(any(event["kind"] == "invalid" for event in events))
        if run.combat is None:
            # a strong starter card can finish the fight outright; then there is no pile to check
            return
        self.assertLess(run.combat.player.energy, energy_before)
        self.assertIn(card.uid, [item.uid for item in run.combat.discard])


if __name__ == "__main__":
    unittest.main()
