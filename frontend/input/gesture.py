"""Gesture input: a pose-frame source plus stability filtering.

A gesture only fires after N identical frames, and then stays quiet for a cooldown, which is
what keeps a held hand from firing the same card ten times.
"""

import json

from .gesture_mapper import map_frame

STABLE_FRAMES = 3
COOLDOWN_FRAMES = 4


class ListFrameSource:
    name = "list-frames"

    def __init__(self, frames):
        self._frames = list(frames)

    def frames(self):
        for frame in self._frames:
            yield frame


class FileFrameSource(ListFrameSource):
    name = "file-frames"

    @classmethod
    def from_file(cls, path: str) -> "FileFrameSource":
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            data = data.get("frames") or []
        return cls(data)


class JsonLineFrameSource:
    name = "jsonl-frames"

    def __init__(self, lines):
        self.lines = list(lines)

    def frames(self):
        for line in self.lines:
            line = (line or "").strip()
            if not line:
                continue
            yield json.loads(line)


class GestureInput:
    name = "gesture"

    def __init__(self, source, stable: int = STABLE_FRAMES, cooldown: int = COOLDOWN_FRAMES, mapper=map_frame):
        self.source = source
        self.stable = max(1, int(stable))
        self.cooldown = max(0, int(cooldown))
        self.mapper = mapper
        self.stopped = False
        self.dropped = 0

    def capabilities(self) -> dict:
        return {
            "available": True,
            "detail": f"手势帧源：{getattr(self.source, 'name', 'unknown')}（{self.stable} 帧稳定判定）",
        }

    def start(self, sink) -> None:
        streak = 0
        last = None
        cooldown = 0
        armed = True
        for frame in self.source.frames():
            if self.stopped:
                return
            gesture = (frame or {}).get("gesture")
            streak = streak + 1 if gesture == last else 1
            last = gesture
            if cooldown > 0:
                cooldown -= 1
                continue
            if not armed:
                if not gesture:
                    armed = True
                continue
            if not gesture or streak < self.stable:
                continue
            intent = self.mapper(frame)
            if intent is None:
                self.dropped += 1
                continue
            armed = False
            cooldown = self.cooldown
            sink(intent)

    def stop(self) -> None:
        self.stopped = True
