"""Optional hand-tracker adapters for the continuous game pointer.

Importing this module loads only the standard library. Constructing a tracker loads
its selected detector; it never opens a camera or downloads model files. Inputs
are BGR camera frames, already mirrored by the caller if desired. Handedness is
reported in that input image's convention and stays parallel to the returned hands.
"""

from pathlib import Path
import sys
import time


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TRAINING_DIR = PROJECT_ROOT / 'training'
DEFAULT_MODEL = TRAINING_DIR / 'models' / 'hand_landmarker.task'


class PointerTracker:
    """Return image-normalized ``(21, 3)`` float32 landmark arrays.

    ``hand_ids`` contains ``'Left'``/``'Right'`` only when MediaPipe's handedness
    score is at least 0.7; otherwise it contains ``None``. These are association
    hints, not unique tracking IDs. ``last_ms`` measures preprocessing, inference
    and result conversion for the latest call, excluding camera capture.
    """

    def __init__(self, detector='mediapipe', max_hands=2):
        if detector not in ('mediapipe', 'yolo'):
            raise ValueError("detector must be 'mediapipe' or 'yolo'")
        if isinstance(max_hands, bool) or not isinstance(max_hands, int) or max_hands < 1:
            raise ValueError('max_hands must be a positive integer')
        self.detector = detector
        self.max_hands = max_hands
        self.hand_ids = []
        self.last_ms = 0.0
        self.last_timestamp_ms = -1
        self._closed = False
        self._landmarker = None
        self._yolo = None
        self._mp = None

        # The YOLO module must configure its working cuDNN path before importing
        # torch. The MediaPipe-only path does not initialize YOLO or torch here.
        if detector == 'yolo':
            directory = str(TRAINING_DIR)
            if directory not in sys.path:
                sys.path.insert(0, directory)
            import yolo_hand

            self._yolo = yolo_hand.YoloHandTracker(max_hands=max_hands)
        else:
            if not DEFAULT_MODEL.is_file():
                raise FileNotFoundError(f'Hand landmark model is missing: {DEFAULT_MODEL}')
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision

            self._mp = mp
            self._landmarker = vision.HandLandmarker.create_from_options(
                vision.HandLandmarkerOptions(
                    base_options=mp_python.BaseOptions(model_asset_path=str(DEFAULT_MODEL)),
                    running_mode=vision.RunningMode.VIDEO,
                    num_hands=max_hands,
                    min_hand_detection_confidence=0.5,
                    min_hand_presence_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            )

        import cv2
        import numpy as np

        self._cv2 = cv2
        self._np = np

    def process(self, frame_bgr):
        if self._closed:
            raise RuntimeError('PointerTracker is closed')
        started = time.perf_counter()
        self.hand_ids = []
        try:
            np = self._np
            if (not isinstance(frame_bgr, np.ndarray) or frame_bgr.ndim != 3 or
                    frame_bgr.shape[2] != 3 or frame_bgr.shape[0] == 0 or frame_bgr.shape[1] == 0 or
                    frame_bgr.dtype != np.uint8):
                raise ValueError('Expected a non-empty uint8 BGR image with three channels')

            if self.detector == 'yolo':
                hands = []
                for hand in self._yolo.process(frame_bgr)[:self.max_hands]:
                    points = np.asarray(hand, dtype=np.float32)
                    if points.shape == (21, 3) and np.isfinite(points).all():
                        hands.append(points)
                        self.hand_ids.append(None)
                return hands

            rgb = self._cv2.cvtColor(frame_bgr, self._cv2.COLOR_BGR2RGB)
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
            # VIDEO requires strictly increasing timestamps even when two calls
            # happen within one millisecond. Do not assume a fixed camera FPS.
            timestamp = max(self.last_timestamp_ms + 1, time.monotonic_ns() // 1_000_000)
            self.last_timestamp_ms = timestamp
            result = self._landmarker.detect_for_video(image, timestamp)
            handedness = result.handedness or []
            hands = []
            for index, landmarks in enumerate((result.hand_landmarks or [])[:self.max_hands]):
                points = np.asarray([[point.x, point.y, point.z] for point in landmarks], dtype=np.float32)
                if points.shape != (21, 3) or not np.isfinite(points).all():
                    continue
                categories = handedness[index] if index < len(handedness) else []
                category = max(categories, key=lambda item: item.score, default=None)
                identity = None
                if category is not None and category.score >= .7 and category.category_name in ('Left', 'Right'):
                    identity = category.category_name
                hands.append(points)
                self.hand_ids.append(identity)
            return hands
        finally:
            self.last_ms = (time.perf_counter() - started) * 1000

    def close(self):
        if self._closed:
            return
        self._closed = True
        self.hand_ids = []
        try:
            if self._landmarker is not None:
                self._landmarker.close()
            if self._yolo is not None:
                self._yolo.close()
        finally:
            self._landmarker = None
            self._yolo = None

    def __enter__(self):
        return self

    def __exit__(self, _type, _value, _traceback):
        self.close()
