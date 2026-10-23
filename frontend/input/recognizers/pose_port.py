"""Pose/hand-tracking port.

A frame is a plain dict: {"gesture": "pinch", "confidence": 0.93, "target": 1}.
Implement this with mediapipe/OpenCV and pass it to frontend.input.gesture.GestureInput;
gesture_mapper, intents, presenter and views stay untouched.
"""

from typing import Protocol


class PoseFrameSource(Protocol):
    name: str

    def frames(self):
        """Yield frame dicts as they are captured."""
