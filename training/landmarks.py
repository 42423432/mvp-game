"""Hand landmarks -> fixed-size feature vector.

One frame becomes 128 floats: two hands x 21 points x (x, y, z), wrist-relative and scaled by
hand size, plus a presence flag per hand. Works with either the legacy `mediapipe.solutions.hands`
API or the newer `mediapipe.tasks` HandLandmarker (which needs a .task model file).
"""

import os
import urllib.request

import cv2
import numpy as np

MAX_HANDS = 2
POINTS = 21
FEATURE_DIM = MAX_HANDS * POINTS * 3 + MAX_HANDS  # 128

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "hand_landmarker.task")


def ensure_model(path=None, url=MODEL_URL):
    path = path or DEFAULT_MODEL
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print(f"downloading {url} -> {path}")
    urllib.request.urlretrieve(url, path)
    return path


def open_camera(index=0, width=640, height=480):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return cap


class HandTracker:
    def __init__(self, max_hands=MAX_HANDS, min_confidence=0.35, model_path=None, legacy=None, fast=False):
        self.max_hands = max_hands
        self.fast = fast
        self.legacy = legacy
        self._hands = None
        self._landmarker = None
        self._flip_landmarker = None
        self._onnx = None
        self._yolo = None
        self._timestamp = 0
        self._flip_timestamp = 0
        self._fallback_tick = 0
        self.expect_hand = True
        if legacy is None:
            solutions = getattr(mediapipe_module(), "solutions", None)
            legacy = bool(solutions and hasattr(solutions, "hands"))
        if legacy:
            import mediapipe as mp

            self._hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=max_hands,
                min_detection_confidence=min_confidence,
                min_tracking_confidence=0.35,
                model_complexity=0,
            )
        else:
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision

            model_path = ensure_model(model_path)

            def make_landmarker():
                base = mp_python.BaseOptions(model_asset_path=model_path)
                return vision.HandLandmarker.create_from_options(
                    vision.HandLandmarkerOptions(
                        base_options=base,
                        running_mode=vision.RunningMode.VIDEO,
                        num_hands=max_hands,
                        min_hand_detection_confidence=min_confidence,
                        min_hand_presence_confidence=0.35,
                        min_tracking_confidence=0.35,
                    )
                )

            self._landmarker = make_landmarker()
            self._flip_landmarker = make_landmarker()

    def _detect(self, frame_bgr, landmarker, timestamp_attr):
        import mediapipe as mp

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp = getattr(self, timestamp_attr) + 33
        setattr(self, timestamp_attr, timestamp)
        result = landmarker.detect_for_video(image, timestamp)
        return [
            np.array([[p.x, p.y, p.z] for p in item], dtype=np.float32)
            for item in result.hand_landmarks or []
        ]

    def process(self, frame_bgr):
        """Return a list of (21, 3) float arrays, image-normalised.

        MediaPipe can drop a visible hand for a few frames. We try the original frame, then a
        horizontally flipped frame, then a padded frame; the flip/pad coordinates are mapped back
        to the original image. This is a detector ensemble, not a new model.
        """
        if self.legacy:
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            result = self._hands.process(rgb)
            return [
                np.array([[p.x, p.y, p.z] for p in item.landmark], dtype=np.float32)
                for item in result.multi_hand_landmarks or []
            ]

        yolo_hands = self._yolo_fallback(frame_bgr)
        if yolo_hands:
            return yolo_hands

        # Fast collection mode: the YOLO detector is the only detector. The MediaPipe/ONNX
        # fallback chain costs 100ms+ per frame and is unnecessary while recording.
        if self.fast:
            return []

        # While recording `rest` there should be no hand at all; skip the expensive fallback
        # chain. For the other classes, only retry the flip/pad/ONNX fallbacks every third frame.
        if not self.expect_hand:
            return []
        self._fallback_tick += 1

        hands = self._detect(frame_bgr, self._landmarker, "_timestamp")
        if hands:
            return hands
        if self._fallback_tick % 3:
            return []

        if self._flip_landmarker is not None:
            flipped = cv2.flip(frame_bgr, 1)
            hands = self._detect(flipped, self._flip_landmarker, "_flip_timestamp")
            if hands:
                for points in hands:
                    points[:, 0] = 1.0 - points[:, 0]
                return hands

        border = 0.12
        top = int(frame_bgr.shape[0] * border)
        side = int(frame_bgr.shape[1] * border)
        padded = cv2.copyMakeBorder(frame_bgr, top, top, side, side, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        hands = self._detect(padded, self._landmarker, "_timestamp")
        if hands:
            for points in hands:
                points[:, 0] = (points[:, 0] - border) / (1.0 - 2.0 * border)
                points[:, 1] = (points[:, 1] - border) / (1.0 - 2.0 * border)
                points[:, :2] = np.clip(points[:, :2], 0.0, 1.0)
            return hands

        return self._onnx_fallback(frame_bgr)

    def _yolo_fallback(self, frame_bgr):
        if self._yolo is None:
            try:
                from yolo_hand import YoloHandTracker

                self._yolo = YoloHandTracker(max_hands=self.max_hands)
            except Exception as exc:  # noqa: BLE001
                print("YOLO hand detector unavailable:", exc)
                self._yolo = False
        if not self._yolo:
            return []
        try:
            return self._yolo.process(frame_bgr)
        except Exception as exc:  # noqa: BLE001
            print("YOLO hand detector failed:", exc)
            return []

    def _onnx_fallback(self, frame_bgr):
        if self._onnx is None:
            try:
                from onnx_hand import OnnxHandTracker

                self._onnx = OnnxHandTracker(max_hands=self.max_hands)
            except Exception as exc:  # noqa: BLE001
                print("ONNX hand fallback unavailable:", exc)
                self._onnx = False
        if not self._onnx:
            return []
        try:
            return self._onnx.process(frame_bgr)
        except Exception as exc:  # noqa: BLE001
            print("ONNX hand fallback failed:", exc)
            return []

    def vector(self, hands):
        """Two-hand feature vector; order by wrist x so left/right stay stable."""
        ordered = sorted(hands, key=lambda pts: float(pts[0, 0]))[: self.max_hands]
        parts = []
        flags = []
        for index in range(self.max_hands):
            if index < len(ordered):
                pts = ordered[index].copy()
                scale = float(np.linalg.norm(pts[:, :2] - pts[0, :2], axis=1).max()) or 1.0
                parts.append((pts - pts[0]) / scale)
                flags.append(1.0)
            else:
                parts.append(np.zeros((POINTS, 3), dtype=np.float32))
                flags.append(0.0)
        flat = np.concatenate([part.reshape(-1) for part in parts] + [np.array(flags, dtype=np.float32)])
        return flat.astype(np.float32)

    def draw(self, frame, hands):
        height, width = frame.shape[:2]
        for pts in hands:
            for x, y, z in pts:
                cv2.circle(frame, (int(x * width), int(y * height)), 3, (0, 255, 140), -1)
            cv2.circle(frame, (int(pts[8, 0] * width), int(pts[8, 1] * height)), 6, (255, 200, 60), 1)
        return frame

    def close(self):
        if self._landmarker is not None:
            self._landmarker.close()
        if self._flip_landmarker is not None:
            self._flip_landmarker.close()
        if self._onnx:
            self._onnx.close()
        if self._yolo:
            self._yolo.close()
        if self._hands is not None:
            self._hands.close()


def mediapipe_module():
    import mediapipe

    return mediapipe


def target_from_hands(hands, width):
    """Point/pinch targets map the index fingertip to one of three columns."""
    if not hands:
        return None
    tip = hands[0][8]
    column = min(2, max(0, int(float(tip[0]) * 3)))
    return column + 1


def estimate_fingers(points):
    """Rough extended-finger count (0..5) from normalised landmarks.

    A collection aid, not a classifier: it only helps the user hold the intended shape. Tips are
    compared against the wrist and the thumb against the index metacarpal.
    """
    wrist = points[0][:2]
    extended = 0
    for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)):
        if np.linalg.norm(points[tip][:2] - wrist) > np.linalg.norm(points[pip][:2] - wrist) * 1.12:
            extended += 1
    if np.linalg.norm(points[4][:2] - points[9][:2]) > np.linalg.norm(points[3][:2] - points[9][:2]) * 1.15:
        extended += 1
    return extended


def hand_shape(points):
    """Per-finger extension flags for live form feedback (2D heuristic).

    Pointing = index True, thumb False. Thumbs-up = thumb True, index False. This is what the
    collection window shows so a pointing hand cannot silently be recorded as a thumbs-up.
    """
    wrist = points[0][:2]

    def extended(tip, pip):
        return bool(np.linalg.norm(points[tip][:2] - wrist) > np.linalg.norm(points[pip][:2] - wrist) * 1.12)

    thumb = bool(
        np.linalg.norm(points[4][:2] - points[9][:2]) > np.linalg.norm(points[3][:2] - points[9][:2]) * 1.15
    )
    return {
        "thumb": thumb,
        "index": extended(8, 6),
        "middle": extended(12, 10),
        "ring": extended(16, 14),
        "pinky": extended(20, 18),
    }
