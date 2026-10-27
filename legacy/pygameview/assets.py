"""Runtime access to the SVG-derived art.

The art itself lives as SVG in assets/svg (editable source) and is rasterised by
assets/render.mjs into assets/generated. This module loads those PNGs once, keeps them
scaled, and returns None when an asset is missing so the view can fall back to vector drawing.
"""

import os

import pygame

# legacy/pygameview/assets.py -> legacy/ -> repo root (three levels, not four)
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSET_DIR = os.path.join(_PROJECT_ROOT, "assets", "generated")

KIND_KEY = {"攻击": "attack", "技能": "skill", "能力": "power"}
INTENT_KEY = {
    "attack": "attack",
    "attack_multi": "attack_multi",
    "block": "block",
    "debuff": "debuff",
    "buff": "buff",
}

_loaded = {}
_scaled = {}
_missing = set()


def available(name: str) -> bool:
    if name in _loaded:
        return _loaded[name] is not None
    return os.path.exists(os.path.join(ASSET_DIR, f"{name}.png"))


def load(name: str):
    """Load one PNG once; None when the pipeline has not been run."""
    if name in _loaded:
        return _loaded[name]
    path = os.path.join(ASSET_DIR, f"{name}.png")
    surface = None
    if os.path.exists(path):
        try:
            surface = pygame.image.load(path).convert_alpha()
        except pygame.error:
            surface = None
    _loaded[name] = surface
    return surface


def scaled(name: str, size):
    key = (name, size)
    cached = _scaled.get(key)
    if cached is not None:
        return cached
    base = load(name)
    if base is None:
        return None
    surface = pygame.transform.smoothscale(base, size) if base.get_size() != size else base
    _scaled[key] = surface
    return surface


def card_body(kind_label: str, size):
    return scaled(f"card_body_{KIND_KEY.get(kind_label, 'attack')}", size)


def card_frame(rarity: str, size):
    return scaled(f"card_frame_{rarity or 'common'}", size)


def enemy(def_id: str, size):
    if not def_id:
        return None
    return scaled(f"enemy_{def_id}", size)


def icon(name: str, size):
    return scaled(f"icon_{name}", size)


def reset() -> None:
    """Drop cached surfaces (they die with pygame.quit())."""
    _loaded.clear()
    _scaled.clear()
