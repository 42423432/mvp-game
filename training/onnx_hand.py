"""ONNX hand detector fallback.

Uses OpenCV Zoo's MediaPipe palm detector + hand-pose ONNX models (Apache 2.0), run through
onnxruntime. Same (21, 3) image-normalised output as HandTracker.process.
"""

import os
import sys

import numpy as np
import onnxruntime as ort

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")
sys.path.insert(0, os.path.join(HERE, "onnx_models"))

from mp_palmdet import MPPalmDet  # noqa: E402
from mp_handpose import MPHandPose  # noqa: E402


class PalmORT:
    _preprocess = MPPalmDet._preprocess
    _postprocess = MPPalmDet._postprocess

    def __init__(self, model_path, score_threshold=0.35, nms_threshold=0.3):
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        self.input_size = np.array([192, 192])
        self.anchors = MPPalmDet._load_anchors(None)
        self.score_threshold = score_threshold
        self.nms_threshold = nms_threshold
        self.topK = 5000

    def infer(self, image):
        height, width = image.shape[:2]
        blob, pad_bias = self._preprocess(image)
        outputs = self.session.run(None, {self.input_name: blob})
        return self._postprocess(outputs, np.array([width, height]), pad_bias)


class PoseORT:
    _cropAndPadFromPalm = MPHandPose._cropAndPadFromPalm
    _preprocess = MPHandPose._preprocess
    _postprocess = MPHandPose._postprocess

    def __init__(self, model_path, conf_threshold=0.35):
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        self.input_size = np.array([224, 224])
        self.conf_threshold = conf_threshold
        self.PALM_LANDMARK_IDS = [0, 5, 9, 13, 17, 1, 2]
        self.PALM_LANDMARKS_INDEX_OF_PALM_BASE = 0
        self.PALM_LANDMARKS_INDEX_OF_MIDDLE_FINGER_BASE = 2
        self.PALM_BOX_PRE_SHIFT_VECTOR = [0, 0]
        self.PALM_BOX_PRE_ENLARGE_FACTOR = 4
        self.PALM_BOX_SHIFT_VECTOR = [0, -0.4]
        self.PALM_BOX_ENLARGE_FACTOR = 3
        self.HAND_BOX_SHIFT_VECTOR = [0, -0.1]
        self.HAND_BOX_ENLARGE_FACTOR = 1.65

    def infer(self, image, palm):
        try:
            blob, bbox, angle, rotation, pad_bias = self._preprocess(image, palm)
            outputs = self.session.run(None, {self.input_name: blob})
            return self._postprocess(outputs, bbox, angle, rotation, pad_bias)
        except Exception:
            # A malformed palm crop must not kill the whole detector; skip this hand.
            return None


class OnnxHandTracker:
    def __init__(self, max_hands=2, score_threshold=0.35):
        self.max_hands = max_hands
        self.palm = PalmORT(os.path.join(MODELS, "palm_detection_mediapipe.onnx"), score_threshold)
        self.pose = PoseORT(os.path.join(MODELS, "handpose_estimation_mediapipe.onnx"), score_threshold)

    def process(self, frame_bgr):
        height, width = frame_bgr.shape[:2]
        palms = self.palm.infer(frame_bgr)
        hands = []
        for palm in palms[: self.max_hands]:
            result = self.pose.infer(frame_bgr, palm)
            if result is None:
                continue
            points = result[4:67].reshape(21, 3).astype(np.float32).copy()
            points[:, 0] /= max(1, width)
            points[:, 1] /= max(1, height)
            points[:, 2] /= max(1, width)
            hands.append(points)
        hands.sort(key=lambda points: float(points[0, 0]))
        return hands

    def close(self):
        self.palm = None
        self.pose = None
