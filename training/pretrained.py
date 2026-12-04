"""MediaPipe's pretrained Gesture Recognizer as a bootstrap (no custom data needed).

It knows seven canned gestures; we map the ones that match our vocabulary. Everything else
(pinch, 1/3 fingers, swipes, push, wave) still needs the custom MLP trained from webcam samples.
"""

import os
import urllib.request

import cv2
import numpy as np

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/"
    "gesture_recognizer/float16/1/gesture_recognizer.task"
)
DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "gesture_recognizer.task")

# MediaPipe category -> our label. None means "recognised, but outside our intent vocabulary".
LABEL_MAP = {
    "Closed_Fist": "fist",
    "Pointing_Up": "point",
    "Thumb_Up": "thumb_up",
    "Victory": "fingers_2",
    "Open_Palm": "open_palm",
    "Thumb_Down": "thumb_down",
    "ILoveYou": None,
}


def ensure_model(path=None, url=MODEL_URL):
    path = path or DEFAULT_MODEL
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print(f"downloading {url} -> {path}")
    urllib.request.urlretrieve(url, path)
    return path


class PretrainedGestures:
    name = "mediapipe-gesture-recognizer"

    def __init__(self, model_path=None, min_confidence=0.5, num_hands=2):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        model_path = ensure_model(model_path)
        self._mp = mp
        self._recognizer = vision.GestureRecognizer.create_from_options(
            vision.GestureRecognizerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=model_path),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=num_hands,
                min_hand_detection_confidence=min_confidence,
                min_hand_presence_confidence=min_confidence,
                min_tracking_confidence=0.5,
            )
        )
        self._timestamp = 0

    def recognize(self, frame_bgr):
        """Return [(raw_category, score, mapped_label_or_None), ...] per hand."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        self._timestamp += 33
        result = self._recognizer.recognize_for_video(image, self._timestamp)
        found = []
        for categories in result.gestures or []:
            if not categories:
                continue
            top = categories[0]
            raw = str(top.category_name or "")
            found.append((raw, float(top.score), LABEL_MAP.get(raw)))
        return found

    def close(self):
        self._recognizer.close()
