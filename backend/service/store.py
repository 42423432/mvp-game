"""Store port. Three interchangeable implementations live next to this file."""

from abc import ABC, abstractmethod


class Store(ABC):
    name = "abstract"

    @abstractmethod
    def save(self, run_data: dict) -> None: ...

    @abstractmethod
    def load(self, session_id: str):
        """Return the stored run dict, or None."""

    @abstractmethod
    def sessions(self) -> list: ...
