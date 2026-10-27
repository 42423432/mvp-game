"""Palette, fonts and geometry for the pygame view."""

import os

import pygame

WIDTH = 1280
HEIGHT = 760
FPS = 60

BG_TOP = (13, 15, 24)
BG_BOTTOM = (30, 24, 44)
PANEL = (28, 33, 48)
PANEL_LIGHT = (40, 48, 68)
PANEL_EDGE = (62, 74, 104)
TEXT = (236, 241, 250)
MUTED = (146, 158, 182)
ACCENT = (245, 181, 61)
GOLD = (250, 204, 21)
GOOD = (74, 222, 128)
BAD = (248, 113, 113)
HP = (239, 68, 68)
BLOCK = (96, 165, 250)
ENERGY = (56, 189, 248)
POISON = (163, 230, 53)

KIND_TOP = {
    "攻击": (182, 60, 60), "技能": (44, 96, 172), "能力": (116, 66, 172),
    "attack": (182, 60, 60), "skill": (44, 96, 172), "power": (116, 66, 172),
}
KIND_BOTTOM = {
    "攻击": (96, 26, 34), "技能": (20, 42, 86), "能力": (50, 24, 86),
    "attack": (96, 26, 34), "skill": (20, 42, 86), "power": (50, 24, 86),
}
KIND_EDGE = {
    "攻击": (244, 128, 128), "技能": (124, 180, 244), "能力": (190, 146, 248),
    "attack": (244, 128, 128), "skill": (124, 180, 244), "power": (190, 146, 248),
}

CARD_W = 150
CARD_H = 210
CARD_GAP = 14
HAND_Y = HEIGHT - CARD_H - 52

FIELD_W = WIDTH - 480
ENEMY_W = 250
ENEMY_H = 168
ENEMY_GAP = 22
LOG_RECT = (FIELD_W + 12, 116, WIDTH - FIELD_W - 36, HEIGHT - 116 - 76)

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
)

_cache = {}


def font_path() -> str:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    return ""


def reset_caches() -> None:
    """Font objects die with pygame.quit(); drop them so a second window can start clean."""
    _cache.clear()


def font(size: int, bold: bool = False) -> pygame.font.Font:
    if not pygame.font.get_init():
        # a previous PygameApp called pygame.quit(); cached Font objects are dead now
        _cache.clear()
        pygame.font.init()
    key = (size, bold)
    cached = _cache.get(key)
    if cached is not None:
        try:
            cached.size("a")
            return cached
        except Exception:  # noqa: BLE001 - font died with a previous pygame.quit()
            _cache.clear()
    if key not in _cache:
        path = font_path()
        if path:
            loaded = pygame.font.Font(path, size)
            loaded.set_bold(bold)
        else:
            loaded = pygame.font.SysFont("arial", size, bold=bold)
        _cache[key] = loaded
    return _cache[key]


FONT_TITLE = 30
FONT_H2 = 21
FONT_BODY = 16
FONT_SMALL = 13
FONT_NUM = 26
