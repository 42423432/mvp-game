"""Every input modality implements this port. Nothing else in the frontend knows the modality."""

from typing import Protocol


class InputPort(Protocol):
    name: str

    def capabilities(self) -> dict:
        """Return {"available": bool, "detail": str} for HUD and fallback decisions."""

    def start(self, sink) -> None:
        """Push Intent objects into sink until stopped or the source is exhausted."""

    def stop(self) -> None:
        """Release hardware/threads; safe to call twice."""
