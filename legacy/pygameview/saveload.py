"""Save-slot index: which session each slot points at, plus display metadata.

The run data itself lives in the backend's json store (var/runs-json/<sid>.json);
this file is only the 3-slot bookmark the launcher reads to offer "继续". Pure
json/os - no pygame - so it can be unit-tested without the optional dependency.
"""

import json
import os

SLOT_COUNT = 3
_INDEX_FILENAME = "pygame_saves.json"


def _check_index(index) -> int:
    """Reject anything that is not 0..SLOT_COUNT-1: a negative index would silently hit the last slot."""
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < SLOT_COUNT:
        raise ValueError(f"slot index must be 0..{SLOT_COUNT - 1}, got {index!r}")
    return index


def _path(base_dir: str) -> str:
    return os.path.join(base_dir, _INDEX_FILENAME)


def load_slots(base_dir: str) -> list:
    """Return SLOT_COUNT entries; each is a metadata dict or None. Never raises."""
    slots = [None] * SLOT_COUNT
    try:
        with open(_path(base_dir), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return slots
    raw = data.get("slots") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return slots
    for index in range(SLOT_COUNT):
        entry = raw[index] if index < len(raw) else None
        if isinstance(entry, dict) and entry.get("session_id"):
            slots[index] = entry
    return slots


def _save(base_dir: str, slots: list) -> None:
    os.makedirs(base_dir, exist_ok=True)
    with open(_path(base_dir), "w", encoding="utf-8") as handle:
        json.dump({"slots": slots}, handle, ensure_ascii=False, indent=1)


def write_slot(base_dir: str, index: int, meta: dict) -> None:
    index = _check_index(index)
    slots = load_slots(base_dir)
    slots[index] = meta
    _save(base_dir, slots)


def clear_slot(base_dir: str, index: int) -> None:
    index = _check_index(index)
    slots = load_slots(base_dir)
    slots[index] = None
    _save(base_dir, slots)
