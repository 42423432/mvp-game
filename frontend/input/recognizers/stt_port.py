"""Speech-to-text port.

No engine ships with this project (it would need an optional dependency and a microphone).
To add real voice input, implement TranscriptSource.lines() with whisper/vosk and pass it to
frontend.input.voice.VoiceInput - the grammar, intents, presenter and views stay untouched.
"""

from typing import Protocol


class TranscriptSource(Protocol):
    name: str

    def lines(self):
        """Yield (text, confidence) pairs as they are recognised."""
