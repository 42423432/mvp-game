import copy

from .store import Store


class MemoryStore(Store):
    name = "memory"

    def __init__(self):
        self._data = {}

    def save(self, run_data: dict) -> None:
        self._data[run_data["session_id"]] = copy.deepcopy(run_data)

    def load(self, session_id: str):
        found = self._data.get(session_id)
        return copy.deepcopy(found) if found is not None else None

    def sessions(self) -> list:
        return sorted(self._data)
