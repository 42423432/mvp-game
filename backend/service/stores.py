"""Store factory used by the CLI and the server."""

from .store_json import JsonFileStore
from .store_memory import MemoryStore
from .store_sqlite import SqliteStore

NAMES = ("memory", "json", "sqlite")


def build_store(name: str, base_dir: str = "var"):
    if name == "memory":
        return MemoryStore()
    if name == "json":
        return JsonFileStore(f"{base_dir}/runs-json")
    if name == "sqlite":
        return SqliteStore(f"{base_dir}/runs.db")
    raise KeyError(f"unknown store: {name}")
