"""Voice input: a transcript source plus the keyword grammar.

No microphone is required to be playable: typed or file transcripts come through the same
path a real speech-to-text engine would use (see recognizers/stt_port.py).
"""

from . import intents as intentlib
from .voice_grammar import parse

CONFIDENCE_FLOOR = 0.35


class ListTranscript:
    name = "list-transcript"

    def __init__(self, lines):
        self._lines = list(lines)

    def lines(self):
        for item in self._lines:
            if isinstance(item, tuple):
                yield item[0], float(item[1])
            else:
                yield str(item), 0.95


class FileTranscript(ListTranscript):
    name = "file-transcript"

    @classmethod
    def from_file(cls, path: str) -> "FileTranscript":
        with open(path, encoding="utf-8") as handle:
            return cls([line.strip() for line in handle if line.strip()])


class CallableTranscript:
    name = "callable-transcript"

    def __init__(self, provider):
        self.provider = provider

    def lines(self):
        for item in self.provider():
            if isinstance(item, tuple):
                yield item[0], float(item[1])
            else:
                yield str(item), 0.95


def intent_from_transcript(text: str, view_model, confidence: float = 0.95):
    context = {
        "screen": getattr(view_model, "screen", None),
        "hand": [
            {"index": card.index, "name": card.name}
            for card in (getattr(view_model, "hand", None) or [])
        ],
        "choices": [
            {"index": choice.index, "label": choice.label}
            for choice in (getattr(view_model, "choices", None) or [])
        ],
        "enemies": [
            {"index": enemy.index, "name": enemy.name}
            for enemy in (getattr(view_model, "enemies", None) or [])
        ],
    }
    intent = parse(text, context)
    if intent is None:
        return None
    intent.confidence = round(min(intent.confidence, confidence), 2)
    return intent


class VoiceInput:
    name = "voice"

    def __init__(self, source, context_provider, min_confidence: float = CONFIDENCE_FLOOR):
        self.source = source
        self.context_provider = context_provider
        self.min_confidence = min_confidence
        self.stopped = False
        self.ignored = 0

    def capabilities(self) -> dict:
        return {
            "available": True,
            "detail": f"语音转写源：{getattr(self.source, 'name', 'unknown')}（语法解析，低置信度会二次确认）",
        }

    def start(self, sink) -> None:
        for text, confidence in self.source.lines():
            if self.stopped:
                return
            view_model = self.context_provider()
            intent = intent_from_transcript(text, view_model, confidence)
            if intent is None or intent.confidence < self.min_confidence:
                self.ignored += 1
                continue
            sink(intent)

    def stop(self) -> None:
        self.stopped = True
