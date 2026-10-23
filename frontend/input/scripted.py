"""Scripted input: replay a recorded intent list. Used by tests, demos and tutorials."""

import json

from . import intents as intentlib


def load_script(path: str) -> list:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        data = data.get("intents") or []
    if not isinstance(data, list):
        raise ValueError("script must be a list of intents")
    return data


def intent_from_dict(item: dict) -> intentlib.Intent:
    kind = item.get("kind")
    if kind not in intentlib.KINDS:
        raise ValueError(f"unknown intent kind: {kind!r}")
    return intentlib.Intent(
        kind=kind,
        payload=dict(item.get("payload") or {}),
        confidence=float(item.get("confidence", 1.0)),
        source=item.get("source", "scripted"),
        raw=item.get("raw", ""),
    )


class ScriptedInput:
    name = "scripted"

    def __init__(self, script):
        self.script = [intent_from_dict(item) if isinstance(item, dict) else item for item in script]
        self.cursor = 0
        self.stopped = False

    @classmethod
    def from_file(cls, path: str) -> "ScriptedInput":
        return cls(load_script(path))

    def capabilities(self) -> dict:
        return {"available": True, "detail": f"剧本回放：{len(self.script)} 个意图"}

    def start(self, sink) -> None:
        while not self.stopped and self.cursor < len(self.script):
            intent = self.script[self.cursor]
            self.cursor += 1
            sink(intent)

    def stop(self) -> None:
        self.stopped = True
