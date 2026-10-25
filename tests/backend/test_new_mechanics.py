"""Four mechanics beyond raw damage: thorns, poison detonation, banked energy, and stun."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import combat as combatus, game_state, mapgen  # noqa: E402
from backend.domain.entities import POISON, STUN, THORNS, CardInstance  # noqa: E402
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

        for card_id, definition in cards.CARD_DEFS.items():
            text = cards.card_text(definition, False) if hasattr(cards, "card_text") else ""
            self.assertNotIn("未知", text or "", f"{card_id} has an unresolved effect hint")


if __name__ == "__main__":
    unittest.main()
