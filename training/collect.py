"""Record hand-gesture windows from the webcam.

Each sample is `window` frames of 128-float landmark vectors, labelled with a gesture id from
gestures.json. Press SPACE (or S) to record one sample, ESC/Q to quit; with --auto it records
continuously every 1.2s. Nothing but landmarks is stored: no video is written.
"""

import argparse
import json
import os
import time
from collections import Counter

import cv2
import numpy as np

from landmarks import FEATURE_DIM, HandTracker, open_camera

HERE = os.path.dirname(os.path.abspath(__file__))


def load_gestures(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_data(path, window):
    if not os.path.exists(path):
        return np.zeros((0, window, FEATURE_DIM), dtype=np.float32), np.zeros((0,), dtype="<U32")
    data = np.load(path, allow_pickle=False)
    X, y = data["X"], data["y"]
    if X.ndim != 3 or X.shape[0] == 0:
        return np.zeros((0, window, FEATURE_DIM), dtype=np.float32), np.zeros((0,), dtype="<U32")
    if X.shape[1] != window:
        raise SystemExit(f"dataset uses window {X.shape[1]}, this run uses {window}; pass --window {X.shape[1]}")
    return X, y


def save_data(path, X, y):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    np.savez_compressed(path, X=X, y=y)


def overlay(frame, label, done, need, window, fps_text=""):
    cv2.rectangle(frame, (0, 0), (frame.shape[1], 74), (18, 14, 10), -1)
    cv2.putText(frame, f"{label}  {done}/{done + need}", (14, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (240, 200, 60), 2)
    cv2.putText(frame, "SPACE record   Q quit" + ("   AUTO" if fps_text else ""), (14, 58),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 220, 200), 1)
    return frame


def capture_window(cap, tracker, window):
    vectors = []
    deadline = time.time() + 3.0
    while len(vectors) < window and time.time() < deadline:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        hands = tracker.process(frame)
        vectors.append(tracker.vector(hands))
        tracker.draw(frame, hands)
        cv2.putText(frame, f"rec {len(vectors)}/{window}", (14, 96),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 210, 120), 2)
        cv2.imshow("collect", frame)
        cv2.waitKey(1)
    return vectors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gestures", default=os.path.join(HERE, "gestures.json"))
    parser.add_argument("--out", default=os.path.join(HERE, "data", "gesture_data.npz"))
    parser.add_argument("--samples", type=int, default=30, help="samples per gesture")
    parser.add_argument("--window", type=int, default=24)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--only", default="", help="comma separated labels")
    parser.add_argument("--auto", action="store_true", help="record every 1.2s without pressing space")
    parser.add_argument("--reset", action="store_true", help="delete existing dataset first")
    args = parser.parse_args()

    data = load_gestures(args.gestures)
    wanted = [item for item in data["gestures"]
              if not args.only or item["label"] in {part.strip() for part in args.only.split(",")}]
    if args.reset and os.path.exists(args.out):
        os.remove(args.out)
    X, y = load_data(args.out, args.window)
    counts = Counter(y.tolist()) if len(y) else Counter()
    tracker = HandTracker(max_hands=2)
    cap = open_camera(args.camera)
    if not cap.isOpened():
        raise SystemExit("camera did not open")

    print(f"dataset: {len(y)} samples -> {args.out}")
    quit_now = False
    for item in wanted:
        label = item["label"]
        done = counts.get(label, 0)
        need = max(0, args.samples - done)
        print(f"\n[{label}] {item['name']} — {item['prompt']}")
        print(f"  {done}/{args.samples} recorded; press SPACE in the preview window")
        while need > 0 and not quit_now:
            ok, frame = cap.read()
            if not ok:
                quit_now = True
                break
            frame = cv2.flip(frame, 1)
            hands = tracker.process(frame)
            tracker.draw(frame, hands)
            overlay(frame, label, done, need, args.window)
            cv2.imshow("collect", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                quit_now = True
                break
            start = key in (32, ord("s")) or args.auto
            if not start:
                continue
            vectors = capture_window(cap, tracker, args.window)
            if len(vectors) < args.window:
                print("  capture incomplete, skipped")
                continue
            X = np.concatenate([X, np.stack(vectors)[None].astype(np.float32)], axis=0)
            y = np.append(y, label)
            done += 1
            need -= 1
            save_data(args.out, X, y)
            print(f"  +1 {label} ({done}/{args.samples})")
            if args.auto:
                time.sleep(1.2)

    cap.release()
    cv2.destroyAllWindows()
    save_data(args.out, X, y)
    print(f"\nsaved {len(y)} samples -> {args.out}")
    print("per gesture:", dict(sorted(Counter(y.tolist()).items())))


if __name__ == "__main__":
    main()
