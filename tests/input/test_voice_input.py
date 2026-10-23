"""VoiceInput end-to-end: transcript source -> grammar -> intents, with confidence gating."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from frontend.input import intents  # noqa: E402
from frontend.input.voice import ListTranscript, VoiceInput, intent_from_transcript  # noqa: E402

VIEW_MODEL = SimpleNamespace(
    screen="combat",
    hand=[SimpleNamespace(index=1, name="打击"), SimpleNamespace(index=2, name="防御")],
    choices=[],
    enemies=[SimpleNamespace(index=1, name="史莱姆")],
)


class VoiceInputTest(unittest.TestCase):
    def test_transcript_drives_intents(self):
        source = ListTranscript(["出牌第一张", "结束回合", "今天天气不错"])
        collected = []
        VoiceInput(source, context_provider=lambda: VIEW_MODEL).start(collected.append)
        self.assertEqual([intents.PLAY_CARD, intents.END_TURN], [intent.kind for intent in collected])

    def test_unrecognised_sentences_are_counted_not_crashing(self):
        voice = VoiceInput(ListTranscript(["嗯……那个……"]), context_provider=lambda: VIEW_MODEL)
        collected = []
        voice.start(collected.append)
        self.assertEqual([], collected)
        self.assertGreaterEqual(voice.ignored, 1)

    def test_recogniser_confidence_caps_grammar_confidence(self):
        intent = intent_from_transcript("出牌第一张", VIEW_MODEL, confidence=0.45)
        self.assertLessEqual(intent.confidence, 0.45)
        self.assertTrue(intent.needs_confirmation)

    def test_low_confidence_below_floor_is_dropped(self):
        source = ListTranscript([("出牌第一张", 0.1)])
        collected = []
        VoiceInput(source, context_provider=lambda: VIEW_MODEL, min_confidence=0.35).start(collected.append)
        self.assertEqual([], collected)


if __name__ == "__main__":
    unittest.main()
