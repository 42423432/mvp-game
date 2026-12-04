"""Geometric features from stored hand landmarks.

The raw vector already carries (x, y, z) per landmark, so we can derive orientation-tolerant
features without re-recording: finger joint angles, tip distances, the palm normal and explicit
thumb-direction features. Each frame becomes 76 numbers (two hands x 37 + presence flags); a
24-frame window is summarised by mean/std/min/max (304 numbers) for a small MLP.
"""

import numpy as np

PER_HAND = 37
FRAME_DIM = 2 * PER_HAND + 2
WINDOW_DIM = FRAME_DIM * 4


def _angle(a, b, c):
    ab = a - b
    cb = c - b
    denominator = np.linalg.norm(ab) * np.linalg.norm(cb)
    if denominator < 1e-8:
        return 0.0
    cosine = float(np.dot(ab, cb) / denominator)
    return float(np.arccos(np.clip(cosine, -1.0, 1.0)))


def hand_geometry(points):
    """37 features: 15 joint angles, 15 distances, 3 palm-normal, 4 thumb-direction."""
    wrist = points[0]
    angles = []
    for mcp, pip, dip, tip in ((5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)):
        angles.append(_angle(wrist, points[mcp], points[pip]))
        angles.append(_angle(points[mcp], points[pip], points[dip]))
        angles.append(_angle(points[pip], points[dip], points[tip]))
    angles.append(_angle(wrist, points[1], points[2]))
    angles.append(_angle(points[1], points[2], points[3]))
    angles.append(_angle(points[2], points[3], points[4]))

    scale = float(np.linalg.norm(points - wrist, axis=1).max()) or 1.0
    tips = [4, 8, 12, 16, 20]
    distances = [float(np.linalg.norm(points[tip] - wrist) / scale) for tip in tips]
    for left in range(5):
        for right in range(left + 1, 5):
            distances.append(float(np.linalg.norm(points[tips[left]] - points[tips[right]]) / scale))

    normal = np.cross(points[5] - wrist, points[17] - wrist)
    length = float(np.linalg.norm(normal)) or 1.0
    normal = normal / length

    # Thumb direction: image y grows downward, so tip above wrist is negative dy. atan2(dx, -dy)
    # is 0 for straight up and pi for straight down; this is what separates thumb_up/thumb_down.
    thumb_tip = points[4]
    dy = float(thumb_tip[1] - wrist[1]) / scale
    dx = float(thumb_tip[0] - wrist[0]) / scale
    dy_index = float(thumb_tip[1] - points[5][1]) / scale
    direction = float(np.arctan2(dx, -dy))
    thumb = [dy, dx, dy_index, direction]

    return np.array(angles + distances + normal.tolist() + thumb, dtype=np.float32)


def frame_geometry(vector):
    """One 128-dim frame -> 76-dim geometric vector."""
    features = np.zeros(FRAME_DIM, dtype=np.float32)
    for hand in range(2):
        if vector[126 + hand] <= 0.5:
            continue
        points = vector[hand * 63:(hand + 1) * 63].reshape(21, 3)
        features[hand * PER_HAND:(hand + 1) * PER_HAND] = hand_geometry(points)
        features[2 * PER_HAND + hand] = 1.0
    return features


def geometry_features(window):
    """One (T, 128) window -> 304-dim window feature vector."""
    frames = np.stack([frame_geometry(vector) for vector in window])
    return np.concatenate([frames.mean(axis=0), frames.std(axis=0), frames.min(axis=0), frames.max(axis=0)]).astype(np.float32)


def geometry_features_batch(windows):
    return np.stack([geometry_features(window) for window in windows]).astype(np.float32)
