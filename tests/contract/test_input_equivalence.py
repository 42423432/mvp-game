"""One intent, four modalities: keyboard text, voice sentence, gesture frames, script.

Each encoding is decoded back and must produce the identical intent, which is the property
that lets any modality drive the same presenter without touching a view.
"""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from frontend.input import intents  # noqa: E402
from frontend.input.gesture import GestureInput, ListFrameSource  # noqa: E402
from frontend.input.keyboard import intent_from_text  # noqa: E402
from frontend.input.scripted import ScriptedInput  # noqa: E402
from frontend.input.voice import intent_from_transcript  # noqa: E402

VIEW_MODEL = SimpleNamespace(
    screen="combat",
    hand=[
        SimpleNamespace(index=1, name="打击"),
        SimpleNamespace(index=2, name="防御"),
    ],
    choices=[SimpleNamespace(index=1, label="战斗")],
    enemies=[SimpleNamespace(index=1, name="史莱姆"), SimpleNamespace(index=2, name="弓手")],
    hud={"target": 1},
)

KEY_TEXT = {
    "play": lambda n: str(n),
    "end": lambda: "e",
    "choose": lambda n: str(n),
    "confirm": lambda: "y",
    "cancel": lambda: "c",
}

VOICE_TEXT = {
    "play": lambda n: f"出牌第{n}张",
    "end": lambda: "结束回合",
    "choose": lambda n: f"选择第{n}个",
    "confirm": lambda: "确认",
    "cancel": lambda: "算了",
}

GESTURE_FRAMES = {
    "play": lambda n: {"gesture": "pinch", "target": n},
    "end": lambda: {"gesture": "palm_push"},
    "choose": lambda n: {"gesture": f"fingers_{n}"},
    "confirm": lambda: {"gesture": "thumb_up"},
    "cancel": lambda: {"gesture": "wave_off"},
}


def decode_keyboard(text, screen="combat"):
    vm = SimpleNamespace(
        screen=screen,
        hand=VIEW_MODEL.hand,
        choices=VIEW_MODEL.choices,
        enemies=VIEW_MODEL.enemies,
        hud=VIEW_MODEL.hud,
    )
    return intent_from_text(text, vm)


def decode_voice(text):
    return intent_from_transcript(text, VIEW_MODEL)


def decode_gesture(frame):
    collected = []
    GestureInput(ListFrameSource([frame] * 3), stable=3, cooldown=0).start(collected.append)
    return collected[0] if collected else None


def decode_script(intent):
    collected = []
    ScriptedInput([{"kind": intent.kind, "payload": dict(intent.payload), "confidence": 1.0}]).start(collected.append)
    return collected[0]


def normalise(intent):
    return (intent.kind, dict(intent.payload))


class InputEquivalenceTest(unittest.TestCase):
    cases = [
        ("play", 1),
        ("play", 2),
        ("end", None),
        ("choose", 1),
        ("confirm", None),
        ("cancel", None),
    ]

    def test_keyboard_voice_gesture_script_agree(self):
        for action, argument in self.cases:
            with self.subTest(action=action, argument=argument):
                key_screen = "reward" if action == "choose" else "combat"
                key_intent = decode_keyboard(
                    KEY_TEXT[action](argument) if argument else KEY_TEXT[action](), key_screen
                )
                voice_intent = decode_voice(VOICE_TEXT[action](argument) if argument else VOICE_TEXT[action]())
                frame = GESTURE_FRAMES[action](argument) if argument else GESTURE_FRAMES[action]()
                gesture_intent = decode_gesture(frame)
                self.assertIsNotNone(key_intent, "keyboard produced no intent")
                self.assertIsNotNone(voice_intent, "voice produced no intent")
                self.assertIsNotNone(gesture_intent, "gesture produced no intent")
                expected = normalise(scripted_reference(action, argument))
                self.assertEqual(expected, normalise(key_intent))
                self.assertEqual(expected, normalise(voice_intent))
                self.assertEqual(expected, normalise(gesture_intent))
                self.assertEqual(expected, normalise(decode_script(key_intent)))


def scripted_reference(action, argument):
    if action == "play":
        return intents.play_card(argument)
    if action == "end":
        return intents.end_turn()
    if action == "choose":
        return intents.choose_option(argument)
    if action == "confirm":
        return intents.confirm()
    return intents.cancel()


if __name__ == "__main__":
    unittest.main()
