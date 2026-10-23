"""Voice grammar: sentences become the same intents the keyboard produces."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from frontend.input import intents  # noqa: E402
from frontend.input.voice_grammar import parse  # noqa: E402

CONTEXT = {
    "screen": "combat",
    "hand": [{"index": 1, "name": "打击"}, {"index": 2, "name": "防御"}],
    "choices": [],
    "enemies": [{"index": 1, "name": "史莱姆"}],
}


class VoiceGrammarTest(unittest.TestCase):
    def test_play_by_index(self):
        intent = parse("出牌第2张", CONTEXT)
        self.assertEqual(intents.PLAY_CARD, intent.kind)
        self.assertEqual("2", intent.payload["ref"])

    def test_play_by_card_name(self):
        intent = parse("打出打击", CONTEXT)
        self.assertEqual(intents.PLAY_CARD, intent.kind)
        self.assertEqual("1", intent.payload["ref"])

    def test_card_name_without_verb_is_accepted_but_less_confident(self):
        with_verb = parse("打出打击", CONTEXT)
        without = parse("打击", CONTEXT)
        self.assertEqual(intents.PLAY_CARD, without.kind)
        self.assertLess(without.confidence, with_verb.confidence)

    def test_end_turn_and_confirm_and_cancel(self):
        self.assertEqual(intents.END_TURN, parse("结束回合", CONTEXT).kind)
        self.assertEqual(intents.CONFIRM, parse("确认", CONTEXT).kind)
        self.assertEqual(intents.CANCEL, parse("算了", CONTEXT).kind)
        self.assertEqual(intents.PAUSE, parse("暂停一下", CONTEXT).kind)

    def test_choose_option_on_non_combat_screen(self):
        intent = parse("选择第二个", {"screen": "reward", "hand": [], "choices": [{"index": 1, "label": "a"}]})
        self.assertEqual(intents.CHOOSE_OPTION, intent.kind)
        self.assertEqual(2, intent.payload["index"])

    def test_hedged_sentence_asks_for_confirmation(self):
        intent = parse("好像是出牌第1张", CONTEXT)
        self.assertTrue(intent.needs_confirmation)

    def test_nonsense_returns_none(self):
        self.assertIsNone(parse("今天天气不错", CONTEXT))
        self.assertIsNone(parse("", CONTEXT))


if __name__ == "__main__":
    unittest.main()
