"""Gesture mapper and stabiliser: frames become intents once, not once per frame."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from frontend.input import intents  # noqa: E402
from frontend.input.gesture import GestureInput, ListFrameSource  # noqa: E402
from frontend.input.gesture_mapper import map_frame  # noqa: E402


class GestureMapperTest(unittest.TestCase):
    def test_pinch_plays_a_card(self):
        intent = map_frame({"gesture": "pinch", "confidence": 0.9, "target": 3})
        self.assertEqual(intents.PLAY_CARD, intent.kind)
        self.assertEqual("3", intent.payload["ref"])

    def test_known_gestures_map(self):
        pairs = {
            "palm_push": intents.END_TURN,
            "thumb_up": intents.CONFIRM,
            "wave_off": intents.CANCEL,
            "fist": intents.PAUSE,
            "point": intents.SELECT_TARGET,
            "swipe_left": intents.NAVIGATE,
            "fingers_2": intents.CHOOSE_OPTION,
        }
        for gesture, kind in pairs.items():
            self.assertEqual(kind, map_frame({"gesture": gesture}).kind, gesture)

    def test_unknown_or_empty_frame_is_ignored(self):
        self.assertIsNone(map_frame({"gesture": None}))
        self.assertIsNone(map_frame({"gesture": "moonwalk"}))
        self.assertIsNone(map_frame({}))

    def test_single_frame_does_not_fire(self):
        collected = []
        GestureInput(ListFrameSource([{"gesture": "pinch", "target": 1}]), stable=3).start(collected.append)
        self.assertEqual([], collected)

    def test_held_gesture_fires_once(self):
        frames = [{"gesture": "pinch", "target": 1} for _ in range(12)]
        collected = []
        GestureInput(ListFrameSource(frames), stable=3, cooldown=4).start(collected.append)
        self.assertEqual(1, len(collected))
        self.assertEqual(intents.PLAY_CARD, collected[0].kind)


if __name__ == "__main__":
    unittest.main()
