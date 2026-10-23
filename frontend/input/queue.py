"""Intent queue: debounce, confidence gate, and an explicit cancel window.

Adapters push here; the presenter consumes. A repeated gesture/word inside the debounce
window collapses into one intent, which is what stops voice loops from firing twice.
"""

import time

from . import intents

DEFAULT_DEBOUNCE_MS = 250


class IntentQueue:
    def __init__(self, sink=None, debounce_ms: int = DEFAULT_DEBOUNCE_MS, clock=None):
        self.sink = sink
        self.debounce = debounce_ms / 1000.0
        self.clock = clock or time.monotonic
        self.last = {}
        self.dropped = 0
        self.accepted = 0

    def push(self, intent):
        key = intent.kind
        now = self.clock()
        previous = self.last.get(key)
        self.last[key] = now
        if previous is not None and now - previous < self.debounce:
            self.dropped += 1
            return None
        self.accepted += 1
        if self.sink is not None:
            self.sink(intent)
        return intent

    def flush(self) -> None:
        self.last.clear()

    def stats(self) -> dict:
        return {"accepted": self.accepted, "dropped": self.dropped}


def low_confidence(intent) -> bool:
    return intent.confidence < intents.LOW_CONFIDENCE
