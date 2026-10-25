"""Boss turn rhythms: composite actions fire every sub-action, and self-heal respects max hp."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import combat as combatus, enemies, game_state, mapgen  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def boss_run(boss_id: str, seed: int = 3, hp_ratio: float = 1.0):
    run = game_state.new_run("boss", "classic", seed)
    run.pending = {"combat_kind": mapgen.BOSS}
    run.screen = "combat"
    combatus.start_combat(run, [boss_id], [])
    enemy = run.combat.enemies[0]
    enemy.hp = max(1, int(enemy.max_hp * hp_ratio))
    return run, enemy


def advance_to(run, enemy, index: int):
    enemy.pattern_index = index
    combatus.set_intents(run)
    return enemy.intent


def composite_index(boss_id: str) -> int:
    """Find the composite turn instead of hard-coding a position (patterns get reordered when tuning)."""
    for index, action in enumerate(enemies.ENEMY_DEFS[boss_id]["patterns"]):
        if action.get("kind") == enemies.COMPOSITE:
            return index
    raise AssertionError(f"{boss_id} has no composite turn")


def boss_heal_value(boss_id: str = "corrupted_bishop") -> int:
    """Read the heal amount from the definition so tuning never breaks the test."""
    for action in enemies.ENEMY_DEFS[boss_id]["patterns"]:
        if action.get("kind") != enemies.COMPOSITE:
            continue
        for sub in action.get("actions", []):
            if sub.get("kind") == enemies.HEAL:
                return int(sub["value"])
    return 0


class CompositeActionTest(unittest.TestCase):
    def test_depth_lord_applies_vulnerable_and_block_in_one_turn(self):
        run, enemy = boss_run("depth_lord")
        intent = advance_to(run, enemy, composite_index("depth_lord"))
        self.assertEqual(enemies.COMPOSITE, intent["kind"])
        self.assertEqual(2, len(intent["actions"]))

        game_state.apply_command(run, cmdlib.end_turn())

        # the debuff lands, then the end-of-turn tick removes one layer
        self.assertEqual(1, run.combat.player.statuses.get("vulnerable"))
        self.assertEqual(15, enemy.block)

    def test_bishop_buffs_and_heals_in_one_turn(self):
        run, enemy = boss_run("corrupted_bishop", hp_ratio=0.5)
        before = enemy.hp
        advance_to(run, enemy, composite_index("corrupted_bishop"))

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(boss_heal_value(), enemy.hp - before, "heal matches the definition")
        self.assertEqual(3, enemy.statuses.get("strength"), "strength applied")

    def test_bishop_heal_does_not_exceed_max_hp(self):
        run, enemy = boss_run("corrupted_bishop", hp_ratio=1.0)
        advance_to(run, enemy, composite_index("corrupted_bishop"))

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertEqual(enemy.max_hp, enemy.hp)

    def test_composite_attack_still_resolves_each_attack(self):
        run, enemy = boss_run("corrupted_bishop")
        advance_to(run, enemy, 2)  # bishop: debuff + attack
        hp_before = run.hp

        game_state.apply_command(run, cmdlib.end_turn())

        self.assertLess(run.hp, hp_before, "attack inside a composite still hits")
        self.assertEqual(1, run.combat.player.statuses.get("weak"))


class IntentLabelTest(unittest.TestCase):
    def test_composite_label_joins_sub_actions(self):
        label = enemies.intent_label(enemies.ENEMY_DEFS["depth_lord"]["patterns"][composite_index("depth_lord")])
        self.assertIn("削弱", label)
        self.assertIn("防御 15", label)
        self.assertIn("+", label)

    def test_heal_label_is_honest(self):
        label = enemies.intent_label(enemies.ENEMY_DEFS["corrupted_bishop"]["patterns"][composite_index("corrupted_bishop")])
        self.assertIn(f"自愈 {boss_heal_value()}", label)

    def test_plain_actions_keep_their_old_labels(self):
        self.assertEqual("攻击 13", enemies.intent_label({"kind": enemies.ATTACK, "value": 13}))
        self.assertEqual("攻击 9×2", enemies.intent_label({"kind": enemies.ATTACK_MULTI, "value": 9, "hits": 2}))


class BossDistinctivenessTest(unittest.TestCase):
    def test_the_two_bosses_do_not_share_a_pattern(self):
        deep = enemies.ENEMY_DEFS["depth_lord"]["patterns"]
        bishop = enemies.ENEMY_DEFS["corrupted_bishop"]["patterns"]
        self.assertNotEqual(deep, bishop)
        heals = [
            sub
            for action in bishop
            if action["kind"] == enemies.COMPOSITE
            for sub in action.get("actions", [])
            if sub["kind"] == enemies.HEAL
        ]
        self.assertTrue(heals, "bishop heals itself somewhere in its rhythm")


if __name__ == "__main__":
    unittest.main()
