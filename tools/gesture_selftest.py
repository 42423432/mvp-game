"""Gesture pipeline smoke test: synthetic landmark data, no camera.

Proves the collect-format -> train -> checkpoint -> predict chain works, and pins the feature
vector contract. It does NOT measure real accuracy: real numbers need webcam data.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAINING = os.path.join(ROOT, "training")
sys.path.insert(0, TRAINING)

from landmarks import FEATURE_DIM, HandTracker, target_from_hands  # noqa: E402


def synthetic(path, labels=("pinch", "fist", "point", "fingers_2"), samples=24, window=24, seed=3):
    rng = np.random.default_rng(seed)
    centres = rng.normal(0, 1, (len(labels), FEATURE_DIM))
    X, y = [], []
    for index, label in enumerate(labels):
        for _ in range(samples):
            X.append(centres[index][None, :] + rng.normal(0, 0.35, (window, FEATURE_DIM)))
            y.append(label)
    np.savez_compressed(path, X=np.stack(X).astype(np.float32), y=np.array(y))
    return np.stack(X).astype(np.float32), np.array(y)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=15)
    args = parser.parse_args()

    # feature-vector contract
    class Dummy:
        max_hands = 2

    vector = HandTracker.vector(Dummy(), [np.zeros((21, 3), dtype=np.float32)])
    assert vector.shape == (FEATURE_DIM,), vector.shape
    assert vector[-2] == 1.0 and vector[-1] == 0.0, vector[-2:]
    assert target_from_hands([np.zeros((21, 3), dtype=np.float32)], 640) == 1
    assert target_from_hands([np.tile([0.9, 0.5, 0.0], (21, 1))], 640) == 3
    print("ok   feature vector is", FEATURE_DIM, "dims and targets map to 1..3")

    with tempfile.TemporaryDirectory() as tmp:
        data_path = os.path.join(tmp, "synthetic.npz")
        model_path = os.path.join(tmp, "synthetic.pt")
        X, y = synthetic(data_path)
        print("ok   synthetic dataset", X.shape, y.shape)

        result = subprocess.run(
            [sys.executable, os.path.join(TRAINING, "train.py"),
             "--data", data_path, "--out", model_path, "--epochs", str(args.epochs)],
            capture_output=True, text=True, cwd=ROOT,
        )
        if result.returncode != 0:
            print(result.stdout[-2000:])
            print(result.stderr[-2000:])
            raise SystemExit("training failed")
        if not os.path.exists(model_path):
            raise SystemExit("training produced no checkpoint")

        with open(os.path.splitext(model_path)[0] + ".json", encoding="utf-8") as handle:
            metrics = json.load(handle)
        if metrics["val_acc"] < 0.8:
            raise SystemExit(f"val_acc too low on separable synthetic data: {metrics['val_acc']:.3f}")
        if metrics["window"] != 24 or metrics["input_dim"] != 24 * FEATURE_DIM or metrics["frame_dim"] != FEATURE_DIM:
            raise SystemExit(
                f"checkpoint contract mismatch: {metrics['window']} / {metrics['input_dim']} / {metrics['frame_dim']}"
            )
        print(f"ok   trained on synthetic data, val_acc {metrics['val_acc']:.3f}, labels {metrics['labels']}")

        import torch
        from train import GestureMLP

        checkpoint = torch.load(model_path, map_location="cpu", weights_only=False)
        model = GestureMLP(int(checkpoint["input_dim"]), len(checkpoint["labels"]))
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
        mean = np.array(checkpoint["mean"], dtype=np.float32)
        std = np.array(checkpoint["std"], dtype=np.float32)
        window = (np.repeat(X[0][:1], 24, axis=0)[None] - mean) / std
        with torch.no_grad():
            predicted = checkpoint["labels"][int(model(torch.from_numpy(window.astype(np.float32))).argmax())]
        if predicted != y[0]:
            raise SystemExit(f"checkpoint predicts {predicted}, expected {y[0]}")
        print("ok   checkpoint reloads and predicts", predicted)

    print("\nOK: gesture pipeline smoke test passed (synthetic; real accuracy still needs camera data)")


if __name__ == "__main__":
    main()
