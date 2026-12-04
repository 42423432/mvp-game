"""YOLO11n-pose hand detector.

Primary hand detector: the community YOLO11n-pose-hands model (trained on the 26k Hand Keypoints
dataset) finds hand boxes + 21 2D keypoints. The ONNX hand-pose model refines those into 3D
landmarks so the existing feature pipeline keeps the same distribution.

The model card notes it is weaker on pinch/swipe but good on open hands; finger-count gestures are
the target here. CPU inference is used because this environment's torch cuDNN is incomplete.
"""

import os
import sysconfig

import numpy as np

# The environment has a broken cuDNN under Conda's Library\bin and a working one under
# site-packages\nvidia\cudnn\bin. Put the working one first before torch loads cuDNN.
_cudnn_bin = os.path.join(sysconfig.get_paths()["purelib"], "nvidia", "cudnn", "bin")
if os.path.isdir(_cudnn_bin):
    _paths = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and "Library\\bin" not in p]
    os.environ["PATH"] = os.pathsep.join([_cudnn_bin] + _paths)
    try:
        os.add_dll_directory(_cudnn_bin)
    except (AttributeError, OSError):
        pass

import torch  # noqa: E402

from onnx_hand import MODELS, PoseORT  # noqa: E402


class YoloHandTracker:
    def __init__(self, max_hands=2, conf=0.3, imgsz=640):
        from ultralytics import YOLO

        self.device = 0 if torch.cuda.is_available() else "cpu"
        self.model = YOLO(os.path.join(MODELS, "yolo11n-pose-hands.pt"))
        self.pose = PoseORT(os.path.join(MODELS, "handpose_estimation_mediapipe.onnx"), conf_threshold=0.3)
        self.max_hands = max_hands
        self.conf = conf
        self.imgsz = imgsz

    def process(self, frame_bgr):
        height, width = frame_bgr.shape[:2]
        try:
            result = self.model.predict(
                frame_bgr, conf=self.conf, imgsz=self.imgsz, verbose=False, device=self.device
            )[0]
        except Exception:
            # A cuDNN failure must not kill the collector; fall back to CPU once.
            self.model.predict(
                frame_bgr, conf=self.conf, imgsz=self.imgsz, verbose=False, device="cpu"
            )
            result = self.model.predict(
                frame_bgr, conf=self.conf, imgsz=self.imgsz, verbose=False, device="cpu"
            )[0]
            self.device = "cpu"
        if result.boxes is None or result.keypoints is None:
            return []
        boxes = result.boxes.xyxy.cpu().numpy()
        points = result.keypoints.xy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()
        hands = []
        order = np.argsort(-scores)
        for index in order[: self.max_hands]:
            box = np.asarray(boxes[index], dtype=np.float32)
            keypoints = np.asarray(points[index], dtype=np.float32)
            if not np.isfinite(box).all() or not np.isfinite(keypoints).all():
                continue
            x1, y1, x2, y2 = (float(value) for value in box)
            x1 = max(0.0, min(width - 1.0, x1))
            y1 = max(0.0, min(height - 1.0, y1))
            x2 = max(0.0, min(width - 1.0, x2))
            y2 = max(0.0, min(height - 1.0, y2))
            if x2 - x1 < 8 or y2 - y1 < 8 or not keypoints.any():
                continue
            box = np.array([x1, y1, x2, y2], dtype=np.float32)
            palm = np.concatenate([box, keypoints[[0, 5, 9, 13, 17, 1, 2]].reshape(-1)])
            result3d = self.pose.infer(frame_bgr, palm)
            if result3d is not None:
                landmarks = result3d[4:67].reshape(21, 3).astype(np.float32).copy()
            else:
                landmarks = np.zeros((21, 3), dtype=np.float32)
                landmarks[:, :2] = keypoints
            landmarks[:, 0] /= max(1, width)
            landmarks[:, 1] /= max(1, height)
            landmarks[:, 2] /= max(1, width)
            hands.append(landmarks)
        hands.sort(key=lambda item: float(item[0, 0]))
        return hands

    def close(self):
        self.model = None
        self.pose = None
