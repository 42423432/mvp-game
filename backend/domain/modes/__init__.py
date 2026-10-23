"""Mode registry. Adding a mode means adding one ModeConfig module."""

import datetime
import hashlib

from . import classic, daily, endless
from .config import ModeConfig

MODES = {
    classic.CONFIG.name: classic.CONFIG,
    daily.CONFIG.name: daily.CONFIG,
    endless.CONFIG.name: endless.CONFIG,
}

DEFAULT_MODE = classic.CONFIG.name


def names() -> list:
    return sorted(MODES)


def config_for(name: str) -> ModeConfig:
    if name not in MODES:
        raise KeyError(f"unknown mode: {name}")
    return MODES[name]


def today_key(now=None) -> str:
    current = now or datetime.date.today()
    return current.strftime("%Y%m%d")


def resolve_seed(name: str, seed=None, now=None) -> int:
    """Daily ignores the caller seed so every client plays the same run that day."""
    config = config_for(name)
    if config.daily:
        if seed is not None:
            return int(seed)
        digest = hashlib.sha256(today_key(now).encode("utf-8")).hexdigest()
        return int(digest[:8], 16)
    if seed is None:
        return int(hashlib.sha256(str(datetime.datetime.now().timestamp()).encode("utf-8")).hexdigest()[:8], 16)
    return int(seed)
