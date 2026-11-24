"""Prediction fusion: let the pretrained MediaPipe recogniser rescue pointing at the camera.

The custom MLP was trained on 2D-visible poses and calls a hand pointing straight at the lens
`rest`/`idle_hand` because the index finger is foreshortened. MediaPipe's canned `Pointing_Up`
classifier still fires on many of those frames, so we use it only as a fallback when the custom
model says "no command", and only above a high confidence threshold.
"""

NEGATIVE_LABELS = {"rest", "idle_hand"}


def fuse_point(custom_label, custom_confidence, pretrained, threshold=0.7):
    """Return (label, confidence, source) when pointing is rescued, else None.

    `pretrained` is the list returned by PretrainedGestures.recognize:
    [(raw_category, score, mapped_label), ...], one entry per detected hand.
    """
    best = 0.0
    for raw, score, _mapped in pretrained or []:
        if raw == "Pointing_Up" and score >= threshold:
            best = max(best, float(score))
    if custom_label in NEGATIVE_LABELS and best > 0:
        return "point", best, "fusion"
    return None
