import json
import os

from .store import Store


class JsonFileStore(Store):
    name = "json"

    def __init__(self, directory: str):
        self.directory = directory
        os.makedirs(self.directory, exist_ok=True)

    def _path(self, session_id: str) -> str:
        safe = "".join(char for char in session_id if char.isalnum() or char in "-_")
        return os.path.join(self.directory, f"{safe}.json")

    def save(self, run_data: dict) -> None:
        path = self._path(run_data["session_id"])
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(run_data, handle, ensure_ascii=False, indent=1)
        os.replace(tmp, path)

    def load(self, session_id: str):
        path = self._path(session_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def sessions(self) -> list:
        return sorted(name[:-5] for name in os.listdir(self.directory) if name.endswith(".json"))
