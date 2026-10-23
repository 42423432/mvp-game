"""Shop node: gold finally has a use, and every purchase is checked against gold."""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.domain import game_state, mapgen, shop  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402


def open_shop(seed: int = 5, gold: int = 200):
    run = game_state.new_run("shop-test", "classic", seed)
    run.floor = 2
    run.gold = gold
    run.pending = {"nodes": [{"id": "f2-0", "kind": mapgen.SHOP, "floor": 2}]}
    run.screen = "map"
    game_state.apply_command(run, cmdlib.choose_option(0))
    return run


class ShopTest(unittest.TestCase):
    def test_entering_shop_builds_stock(self):
        run = open_shop()
        self.assertEqual("shop", run.screen)
        stock = run.pending["shop"]
        self.assertTrue(stock["cards"])
        self.assertLessEqual(len(stock["cards"]), shop.CARDS_ON_SALE)

    def test_buying_a_card_spends_gold_and_adds_it(self):
        run = open_shop(gold=200)
        items = shop.offers(run.pending["shop"], run.gold, run.deck)
        card_slot = next(index for index, item in enumerate(items) if item["slot"] == "card")
        price = items[card_slot]["price"]
        deck_before = len(run.deck)
        gold_before = run.gold
        events = game_state.apply_command(run, cmdlib.choose_option(card_slot))
        self.assertFalse(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(deck_before + 1, len(run.deck))
        self.assertEqual(gold_before - price, run.gold)
        self.assertEqual(deck_before + 1 - 1 + 1, len(run.deck))

    def test_poor_player_cannot_buy(self):
        run = open_shop(gold=0)
        items = shop.offers(run.pending["shop"], run.gold, run.deck)
        card_slot = next(index for index, item in enumerate(items) if item["slot"] == "card")
        snapshot_gold = run.gold
        snapshot_deck = len(run.deck)
        events = game_state.apply_command(run, cmdlib.choose_option(card_slot))
        self.assertTrue(any(event.get("kind") == "invalid" for event in events))
        self.assertEqual(snapshot_gold, run.gold)
        self.assertEqual(snapshot_deck, len(run.deck))

    def test_remove_service_deletes_a_chosen_card(self):
        run = open_shop(gold=200)
        items = shop.offers(run.pending["shop"], run.gold, run.deck)
        remove_slot = next(index for index, item in enumerate(items) if item["slot"] == "remove")
        game_state.apply_command(run, cmdlib.choose_option(remove_slot))
        self.assertEqual("remove", run.pending["shop"]["stage"])
        removal = shop.offers(run.pending["shop"], run.gold, run.deck)
        self.assertEqual(len(run.deck) + 1, len(removal))
        deck_before = len(run.deck)
        gold_before = run.gold
        game_state.apply_command(run, cmdlib.choose_option(0))
        self.assertEqual(deck_before - 1, len(run.deck))
        self.assertEqual(gold_before - shop.REMOVE_PRICE, run.gold)
        self.assertTrue(run.pending["shop"]["removed"])

    def test_removal_can_be_cancelled(self):
        run = open_shop(gold=200)
        items = shop.offers(run.pending["shop"], run.gold, run.deck)
        remove_slot = next(index for index, item in enumerate(items) if item["slot"] == "remove")
        game_state.apply_command(run, cmdlib.choose_option(remove_slot))
        deck_before = len(run.deck)
        cancel_index = len(run.deck)
        game_state.apply_command(run, cmdlib.choose_option(cancel_index))
        self.assertEqual(deck_before, len(run.deck))
        self.assertEqual("menu", run.pending["shop"]["stage"])

    def test_leaving_advances_the_floor(self):
        run = open_shop(gold=0)
        items = shop.offers(run.pending["shop"], run.gold, run.deck)
        leave_slot = next(index for index, item in enumerate(items) if item["slot"] == "leave")
        floor_before = run.floor
        game_state.apply_command(run, cmdlib.choose_option(leave_slot))
        self.assertEqual(floor_before + 1, run.floor)
        self.assertEqual("map", run.screen)

    def test_buying_a_relic_is_one_time(self):
        run = open_shop(gold=500)
        stock = run.pending["shop"]
        stock["relic"] = "anchor"
        items = shop.offers(stock, run.gold, run.deck)
        relic_slot = next(index for index, item in enumerate(items) if item["slot"] == "relic")
        game_state.apply_command(run, cmdlib.choose_option(relic_slot))
        self.assertIn("anchor", run.relics)
        self.assertIsNone(run.pending["shop"]["relic"])
        after = shop.offers(run.pending["shop"], run.gold, run.deck)
        self.assertFalse(any(item["slot"] == "relic" for item in after))


if __name__ == "__main__":
    unittest.main()
