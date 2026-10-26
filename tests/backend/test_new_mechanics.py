"""Four mechanics beyond raw damage: thorns, poison detonation, banked energy, and stun."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import combat as combatus, game_state, mapgen  # noqa: E402
from backend.domain.entities import POISON, STUN, THORNS, STRENGTH, CardInstance  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def make_run(enemies=("golem",), seed=11):
    run = game_state.new_run("mech", "classic", seed)
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    combatus.start_combat(run, list(enemies), [])
    return run


def give_card(run, card_id, uid="c99"):
    card = CardInstance(uid, card_id)
    run.combat.hand = [card]
    run.combat.player.energy = 5
    return card


class ThornsTest(unittest.TestCase):
    def test_thorns_hurt_the_attacker(self):
        run = make_run(("slime",))  # slime opens with an attack
        enemy = run.combat.enemies[0]
        run.combat.player.statuses[THORNS] = 4
        before = enemy.hp
        enemy.pattern_index = 0
        combatus.set_intents(run)
        self.assertEqual("attack", enemy.intent.get("kind"))

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(before - 4, enemy.hp, "4 thorns reflected")

    def test_thorns_stack_from_a_card(self):
        run = make_run()
        card = give_card(run, "thorn_armor")
        game_state.apply_command(run, cmdlib.play_card(card.uid))
        self.assertEqual(3, run.combat.player.statuses.get(THORNS))
        self.assertGreaterEqual(run.combat.player.block, 6)


class DetonateTest(unittest.TestCase):
    def test_detonate_converts_poison_into_damage_and_clears_it(self):
        run = make_run()
        enemy = run.combat.enemies[0]
        enemy.statuses[POISON] = 5
        before = enemy.hp
        card = give_card(run, "detonate")

        game_state.apply_command(run, cmdlib.play_card(card.uid, enemy.eid))

        self.assertEqual(before - 5, enemy.hp, "poison stacks turn into damage")
        self.assertFalse(enemy.statuses.get(POISON), "poison is consumed")

    def test_detonate_on_a_clean_target_does_nothing(self):
        run = make_run()
        enemy = run.combat.enemies[0]
        before = enemy.hp
        card = give_card(run, "detonate")

        game_state.apply_command(run, cmdlib.play_card(card.uid, enemy.eid))

        self.assertEqual(before, enemy.hp)


class BankedEnergyTest(unittest.TestCase):
    def test_meditate_banks_energy_for_next_turn(self):
        run = make_run()
        card = give_card(run, "meditate")

        game_state.apply_command(run, cmdlib.play_card(card.uid))
        self.assertEqual(2, run.combat.energy_next)

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(run.combat.player.max_energy + 2, run.combat.player.energy)
        self.assertEqual(0, run.combat.energy_next, "the bonus is spent once")

    def test_banked_energy_does_not_leak_into_later_turns(self):
        run = make_run()
        card = give_card(run, "meditate")
        game_state.apply_command(run, cmdlib.play_card(card.uid))
        game_state.apply_command(run, cmdlib.end_turn())
        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(run.combat.player.max_energy, run.combat.player.energy)


class StunTest(unittest.TestCase):
    def test_stunned_enemy_skips_its_turn(self):
        run = make_run()
        enemy = run.combat.enemies[0]
        enemy.statuses[STUN] = 1
        hp_before = run.hp
        index_before = enemy.pattern_index

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(hp_before, run.hp, "a stunned enemy deals no damage")
        self.assertFalse(enemy.statuses.get(STUN), "stun is consumed")
        self.assertEqual(index_before + 1, enemy.pattern_index, "its pattern still advances")

    def test_skull_bash_applies_stun(self):
        run = make_run()
        enemy = run.combat.enemies[0]
        card = give_card(run, "skull_bash")

        game_state.apply_command(run, cmdlib.play_card(card.uid, enemy.eid))

        self.assertEqual(1, enemy.statuses.get(STUN))


class CardPoolTest(unittest.TestCase):
    def test_new_cards_are_in_the_pool(self):
        from backend.domain import cards

        for card_id in ("poison_blade", "flurry", "charge_up", "rend", "detonate",
                        "thorn_armor", "meditate", "toxic_cloud", "skull_bash",
                        "blood_rage", "finisher", "thorn_field"):
            self.assertIn(card_id, cards.CARD_DEFS)
            self.assertIn("name", cards.CARD_DEFS[card_id])
            self.assertIn("upgrade", cards.CARD_DEFS[card_id])

    def test_every_card_hint_resolves(self):
        from backend.domain import cards

        for card_id in cards.CARD_DEFS:
            for upgraded in (False, True):
                with self.subTest(card=card_id, upgraded=upgraded):
                    text = cards.describe(card_id, upgraded)
                    self.assertTrue(text, "no description")
                    self.assertNotIn("{", text, "unresolved placeholder in the hint")
                    self.assertNotIn("未知", text)


class AuditRegressionTest(unittest.TestCase):
    """Regressions found by the red-team audit; each one was a real behaviour bug."""

    def test_thorns_kill_settles_the_win_before_the_poison_tick(self):
        """Killing the last enemy with thorns must not let its poison finish the player off."""
        run = make_run(("slime",))
        enemy = run.combat.enemies[0]
        enemy.hp = 3
        enemy.pattern_index = 0
        combatus.set_intents(run)
        run.hp = 10
        run.combat.player.statuses[POISON] = 5
        run.combat.player.statuses[THORNS] = 9

        events = game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(0, enemy.hp, "the enemy died to thorns")
        self.assertNotIn("defeat", [event.get("kind") for event in events])
        self.assertGreater(run.hp, 0, "the player survives the fight it just won")

    def test_detonate_ignores_player_strength(self):
        """Poison stacks are the damage; strength must not inflate the detonation."""
        run = make_run()
        enemy = run.combat.enemies[0]
        enemy.statuses[POISON] = 1
        run.combat.player.statuses[STRENGTH] = 10
        before = enemy.hp
        card = give_card(run, "detonate")

        game_state.apply_command(run, cmdlib.play_card(card.uid, enemy.eid))

        self.assertEqual(before - 1, enemy.hp, "1 poison -> 1 damage, not 11")

    def test_dead_attacker_stops_multi_hit(self):
        """A multi-hit enemy killed by thorns on the first hit must not land the second."""
        run = make_run(("archer",))
        enemy = run.combat.enemies[0]
        enemy.hp = 1
        enemy.pattern_index = 0
        combatus.set_intents(run)
        if enemy.intent.get("kind") != "attack_multi":
            enemy.intent = {"kind": "attack_multi", "value": 5, "hits": 2}
        run.combat.player.statuses[THORNS] = 5
        hp_before = run.hp

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(0, enemy.hp, "first hit killed it via thorns")
        self.assertGreaterEqual(run.hp, hp_before - 5, "at most one hit landed")


if __name__ == "__main__":
    unittest.main()
