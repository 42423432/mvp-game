"""Live recognition: webcam -> model -> GestureInput / gesture commander.

The model emits one label per frame window; GestureInput (frontend/input/gesture.py) does the
3-frame stability check and cooldown, then maps to the same intents the keyboard uses. This is a
tool, not a package: tools/ is allowed to import both training and frontend for integration demos.
"""

import argparse
import os
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRAINING = os.path.join(ROOT, "training")
sys.path.insert(0, ROOT)
sys.path.insert(0, TRAINING)

import cv2
import numpy as np
import torch

from landmarks import HandTracker, open_camera, target_from_hands
from train import GestureMLP
from fusion import fuse_point
from pretrained import PretrainedGestures
from features import geometry_features

from frontend.input.gesture import GestureInput  # noqa: E402


class WebcamSource:
    name = "webcam-hand-landmarks"

    def __init__(self, model_path, camera=0, threshold=0.6, use_pretrained=True, fusion_threshold=0.7):
        checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
        self.labels = checkpoint["labels"]
        self.window = int(checkpoint["window"])
        self.feature_mode = checkpoint.get("feature_mode", "flat")
        self.mean = np.array(checkpoint["mean"], dtype=np.float32)
        self.std = np.array(checkpoint["std"], dtype=np.float32)
        self.model = GestureMLP(int(checkpoint["input_dim"]), len(self.labels))
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()
        self.tracker = HandTracker(max_hands=2)
        self.cap = open_camera(camera)
        if not self.cap.isOpened():
            raise SystemExit("camera did not open")
        self.threshold = threshold
        self.fusion_threshold = fusion_threshold
        self.pretrained = None
        if use_pretrained:
            try:
                self.pretrained = PretrainedGestures()
            except Exception as exc:  # noqa: BLE001
                print("pretrained unavailable:", exc)
        self.buffer = deque(maxlen=self.window)
        self.closed = False

    def _predict(self):
        if len(self.buffer) < self.window:
            return "rest", 0.0
        window = np.stack(self.buffer).astype(np.float32)
        if self.feature_mode == "geom":
            features = geometry_features(window)[None]
        else:
            features = window[None].reshape(1, -1)
        features = (features - self.mean) / self.std
        with torch.no_grad():
            logits = self.model(torch.from_numpy(features))
        probabilities = torch.softmax(logits, dim=1)[0].numpy()
        index = int(probabilities.argmax())
        return self.labels[index], float(probabilities[index])

    def frames(self):
        try:
            while not self.closed:
                ok, frame = self.cap.read()
                if not ok:
                    break
                frame = cv2.flip(frame, 1)
                hands = self.tracker.process(frame)
                self.buffer.append(self.tracker.vector(hands))
                label, confidence = self._predict()
                fusion = None
                gesture = label if label not in ("rest", "idle_hand") and confidence >= self.threshold else None
                if gesture is None and self.pretrained is not None:
                    fusion = fuse_point(label, confidence, self.pretrained.recognize(frame), self.fusion_threshold)
                    if fusion is not None:
                        gesture, confidence, _ = fusion
                target = target_from_hands(hands, frame.shape[1]) if gesture in ("point", "pinch") else None
                self.tracker.draw(frame, hands)
                cv2.rectangle(frame, (0, 0), (frame.shape[1], 78), (18, 14, 10), -1)
                shown = "point*" if fusion else label
                cv2.putText(frame, f"{shown} {confidence:.2f}", (14, 32),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 200, 60), 2)
                cv2.putText(frame, "Q quit", (14, 62),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 220, 200), 1)
                cv2.imshow("gesture live", frame)
                if (cv2.waitKey(1) & 0xFF) in (27, ord("q")):
                    break
                yield {"gesture": gesture, "confidence": confidence, "target": target}
        finally:
            self.closed = True
            self.cap.release()
            cv2.destroyAllWindows()
            self.tracker.close()
            if self.pretrained is not None:
                self.pretrained.close()

    def stop(self):
        self.closed = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.path.join(TRAINING, "models", "gesture_mlp.pt"))
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--threshold", type=float, default=0.6)
    parser.add_argument("--fusion-threshold", type=float, default=0.7,
                        help="pretrained Pointing_Up score needed to rescue rest/idle_hand")
    parser.add_argument("--no-pretrained", action="store_true", help="disable the fallback recogniser")
    parser.add_argument("--stable", type=int, default=3, help="frames before an intent fires")
    parser.add_argument("--cooldown", type=int, default=6)
    args = parser.parse_args()
    if not os.path.exists(args.model):
        raise SystemExit(f"no model at {args.model}; run train.py first")

    source = WebcamSource(args.model, args.camera, args.threshold,
                          use_pretrained=not args.no_pretrained,
                          fusion_threshold=args.fusion_threshold)
    gesture_input = GestureInput(source, stable=args.stable, cooldown=args.cooldown)
    print("live. Q in the preview to quit. Intents print below with 3-frame stability.\n")

    def sink(intent):
        print(f"{intent.describe():<24} conf={intent.confidence:.2f} src={intent.source} raw={intent.raw}")

    try:
        gesture_input.start(sink)
    except KeyboardInterrupt:
        source.stop()
    print("stopped")


if __name__ == "__main__":
    main()
