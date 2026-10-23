"""Guards for issues found in review: negative choice indexes and honest intent numbers."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import combat as combatus, game_state, mapgen  # noqa: E402
from backend.service import projector  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402
from shared.contract.errors import ContractError, ErrorCode  # noqa: E402


def combat_run(seed=5, enemies=("thug",)):
    run = game_state.new_run("guard", "classic", seed)
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    combatus.start_combat(run, list(enemies), [])
    return run


class NegativeIndexTest(unittest.TestCase):
    def test_contract_rejects_negative_index(self):
        with self.assertRaises(ContractError) as caught:
            cmdlib.validate({"type": "ChooseOption", "payload": {"index": -1}})
        self.assertEqual(ErrorCode.BAD_REQUEST, caught.exception.code)

    def test_zero_key_never_becomes_a_negative_index(self):
        from types import SimpleNamespace

        from frontend.input.keyboard import intent_from_text

        view_model = SimpleNamespace(screen="reward", hand=[], choices=[], enemies=[], hud={})
        self.assertIsNone(intent_from_text("0", view_model))
        self.assertIsNone(intent_from_text("-1", view_model))

    def test_positive_index_still_rewards(self):
        run = game_state.new_run("neg", "classic", 5)
        run.pending = {"reward_cards": ["cleave", "inflame", "body_slam"]}
        run.screen = "reward"
        events = game_state.apply_command(run, {"type": "ChooseOption", "payload": {"index": 0}})
        self.assertFalse(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual("map", run.screen)


class IntentHonestyTest(unittest.TestCase):
    def label_and_damage(self, player_statuses=None, enemy_statuses=None, intent=None):
        run = combat_run(seed=7)
        enemy = run.combat.enemies[0]
        enemy.intent = dict(intent or {"kind": "attack", "value": 8})
        enemy.statuses.update(enemy_statuses or {})
        run.combat.player.statuses.update(player_statuses or {})
        label = projector.project(run)["combat"]["enemies"][0]["intent"]["label"]
        hp_before = run.hp
        combatus.damage_player(run, enemy.intent["value"], [], enemy.statuses, enemy.name)
        return label, hp_before - run.hp

    def test_vulnerable_is_folded_into_the_label(self):
        label, damage = self.label_and_damage(player_statuses={"vulnerable": 2})
        self.assertEqual(12, damage)
        self.assertIn("12", label)

    def test_weak_is_folded_into_the_label(self):
        label, damage = self.label_and_damage(enemy_statuses={"weak": 2})
        self.assertEqual(6, damage)
        self.assertIn("6", label)

    def test_strength_is_folded_into_the_label(self):
        label, damage = self.label_and_damage(enemy_statuses={"strength": 4})
        self.assertEqual(12, damage)
        self.assertIn("12", label)

    def test_multi_hit_reports_per_hit_and_total(self):
        run = combat_run(seed=8)
        enemy = run.combat.enemies[0]
        enemy.intent = {"kind": "attack_multi", "value": 5, "hits": 3}
        run.combat.player.statuses["vulnerable"] = 2
        intent = projector.project(run)["combat"]["enemies"][0]["intent"]
        self.assertIn("×3", intent["label"])
        self.assertEqual(7 * 3, intent["expected_damage"], "5 per hit, vulnerable x1.5 -> 7, three hits")


if __name__ == "__main__":
    unittest.main()
