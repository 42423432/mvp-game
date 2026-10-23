"""The only backend surface the frontend knows. Four methods, nothing else."""

from typing import Protocol


class BackendPort(Protocol):
    name: str

    def ping(self) -> dict:
        """Return {"api_version", "modes", ...}."""

    def new_session(self, mode=None, seed=None) -> dict:
        """Return {"session_id", "state"} in the v1 contract shape."""

    def state(self, session_id: str) -> dict:
        """Return {"state"} in the v1 contract shape."""

    def command(self, session_id: str, command: dict) -> dict:
        """Return {"events", "state"} in the v1 contract shape."""
