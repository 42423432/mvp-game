"""Screen drawing. Pure: takes a view model, returns the clickable areas."""

import math
import random

import pygame

from . import assets, theme
from .draw import (
    bar,
    chip,
    draw_nine,
    glow,
    gradient_rect,
    icon,
    intent_icon,
    intent_kind,
    panel,
    shadow,
    text,
    text_outlined,
    top_highlight,
    text_width,
    vertical_gradient,
    wrap,
)


_pointer_source = None


def set_pointer(source) -> None:
    """Let the app translate window coordinates into canvas coordinates (resizing / letterbox)."""
    global _pointer_source
    _pointer_source = source


def pointer():
    if _pointer_source is not None:
        return _pointer_source()
    try:
        return pygame.mouse.get_pos()
    except pygame.error:  # no video mode yet (pure layout tests)
        return (0, 0)


class Layout:
    def __init__(self):
        self.cards = []
        self.enemies = []
        self.buttons = []

    def button(self, rect, action):
        self.buttons.append((rect, action))


_ground_cache = {}


def _ground_layer(size):
    cached = _ground_cache.get(size)
    if cached is not None:
        return cached
    width, height = size
    layer = pygame.Surface(size, pygame.SRCALPHA)
    horizon = int(height * 0.62)
    for row in range(horizon, height):
        ratio = (row - horizon) / max(1, height - horizon)
        pygame.draw.line(layer, (8, 10, 18, int(120 * ratio)), (0, row), (width, row))
    for index in range(-8, 9):
        pygame.draw.line(
            layer, (255, 255, 255, 12),
            (width // 2 + index * 26, horizon), (width // 2 + index * 190, height), 2,
        )
    for step in range(6):
        y = horizon + int((height - horizon) * (step / 6) ** 1.7)
        pygame.draw.line(layer, (255, 255, 255, 10), (0, y), (width, y), 1)
    _ground_cache[size] = layer
    return layer


_vignette_cache = {}
_ember_specs = None
_ember_dots = {}


def _vignette(size):
    """Cached radial darkening toward the edges, a cheap cinematic frame."""
    cached = _vignette_cache.get(size)
    if cached is not None:
        return cached
    small = 96
    base = pygame.Surface((small, small), pygame.SRCALPHA)
    center = small / 2
    edge_radius = small * 0.72
    for y in range(small):
        for x in range(small):
            distance = math.hypot(x - center, y - center) / edge_radius
            if distance > 1:
                base.set_at((x, y), (6, 8, 16, 50))
            elif distance > 0.70:
                ratio = (distance - 0.70) / 0.30
                base.set_at((x, y), (6, 8, 16, int(50 * ratio * ratio)))
    _vignette_cache[size] = pygame.transform.smoothscale(base, size)
    return _vignette_cache[size]


def _embers():
    """Deterministic field of rising candle-motes, warmed by the gold palette."""
    global _ember_specs
    if _ember_specs is None:
        rng = random.Random(21)
        span = theme.HEIGHT + 60
        specs = []
        for _ in range(40):
            specs.append((
                rng.uniform(24, theme.WIDTH - 24),
                rng.uniform(0.0, span),
                rng.choice((1, 2, 2, 3)),
                rng.uniform(14, 46),
                rng.uniform(0.0, 6.28),
                rng.uniform(0.5, 1.4),
            ))
        _ember_specs = specs
    return _ember_specs


def _ember_dot(size, bright):
    key = (size, bright)
    cached = _ember_dots.get(key)
    if cached is not None:
        return cached
    dimension = size * 2 + 2
    dot = pygame.Surface((dimension, dimension), pygame.SRCALPHA)
    center = dimension / 2
    peak = 170 if bright else 84
    for y in range(dimension):
        for x in range(dimension):
            distance = math.hypot(x - center, y - center) / center
            if distance < 1:
                dot.set_at((x, y), (255, 198, 122, int(peak * (1 - distance) ** 2)))
    _ember_dots[key] = dot
    return dot


def _draw_embers(surface):
    ticks = pygame.time.get_ticks() / 1000.0
    span = theme.HEIGHT + 60
    for x, base_y, size, speed, phase, wobble in _embers():
        y = (base_y - ticks * speed) % span - 30
        drift_x = x + math.sin(ticks * wobble + phase * 5.0) * 16
        dot = _ember_dot(size, math.sin(ticks * 2.4 + phase * 9.0) > 0.0)
        surface.blit(dot, (int(drift_x - dot.get_width() / 2), int(y - dot.get_height() / 2)))


def background(surface):
    surface.blit(vertical_gradient((theme.WIDTH, theme.HEIGHT), theme.BG_TOP, theme.BG_BOTTOM), (0, 0))
    layer = pygame.Surface((theme.WIDTH, theme.HEIGHT), pygame.SRCALPHA)
    # warm torchlight rises from the floor; cool depth glows crown the upper corners.
    pygame.draw.circle(layer, (150, 96, 44, 28), (theme.WIDTH // 2, theme.HEIGHT + 120), 620)
    pygame.draw.circle(layer, (196, 130, 60, 20), (theme.WIDTH // 2, theme.HEIGHT + 40), 420)
    pygame.draw.circle(layer, (44, 96, 158, 20), (theme.WIDTH * 0.15, 150), 300)
    pygame.draw.circle(layer, (96, 62, 168, 18), (theme.WIDTH * 0.87, 120), 320)
    pygame.draw.circle(layer, (126, 112, 82, 16), (theme.FIELD_W // 2, 300), 360)
    for x in range(0, theme.WIDTH, 56):
        pygame.draw.line(layer, (150, 180, 230, 7), (x, 100), (x, theme.HEIGHT))
    for y in range(100, theme.HEIGHT, 56):
        pygame.draw.line(layer, (150, 180, 230, 7), (0, y), (theme.WIDTH, y))
    surface.blit(layer, (0, 0))
    surface.blit(_ground_layer((theme.WIDTH, theme.HEIGHT)), (0, 0))
    _draw_embers(surface)
    surface.blit(_vignette((theme.WIDTH, theme.HEIGHT)), (0, 0))


def header(surface, view_model):
    rect = pygame.Rect(24, 16, theme.WIDTH - 48, 82)
    shadow(surface, rect, radius=16, spread=6, alpha=70)
    panel(surface, rect, theme.PANEL, theme.PANEL_EDGE, radius=16)
    top_highlight(surface, rect, radius=16, alpha=22, height=26)
    title = text(surface, view_model.title, (rect.x + 22, rect.y + 12), theme.FONT_TITLE, theme.TEXT, bold=True)
    pygame.draw.line(surface, theme.GOLD, (rect.x + 22, rect.y + 45), (rect.x + 22 + title.width, rect.y + 45), 2)
    subtitle = view_model.subtitle
    extras = [value for value in (view_model.statuses, f"牌组 {view_model.deck_size}") if value]
    if extras:
        subtitle += "   ·   " + "   ·   ".join(extras)
    text(surface, subtitle, (rect.x + 22, rect.y + 50), theme.FONT_SMALL, theme.MUTED)

    hp_rect = pygame.Rect(rect.right - 470, rect.y + 22, 230, 16)
    bar(surface, hp_rect, view_model.hp / max(1, view_model.max_hp), theme.HP)
    heart = assets.icon("heart", (16, 16))
    if heart is not None:
        surface.blit(heart, (hp_rect.x, hp_rect.y + 21))
    text(surface, f"生命 {view_model.hp}/{view_model.max_hp}", (hp_rect.x + (20 if heart else 0), hp_rect.y + 22), theme.FONT_SMALL, theme.MUTED)

    coin = assets.icon("coin", (20, 20))
    if coin is not None:
        surface.blit(coin, (rect.right - 196, rect.y + 20))
    text(surface, f"{view_model.gold}", (rect.right - 170, rect.y + 18), theme.FONT_H2, theme.GOLD, bold=True)
    if view_model.relics:
        names = "、".join(name for name, _ in view_model.relics)
        text(surface, names[:16], (rect.right - 190, rect.y + 48), theme.FONT_SMALL, theme.MUTED)


def energy_orb(surface, view_model):
    center = (96, 178)
    radius = 44
    pulse = 1 + 0.015 * math.sin(pygame.time.get_ticks() / 300)
    for step in range(4, 0, -1):
        layer = pygame.Surface((radius * 3, radius * 3), pygame.SRCALPHA)
        pygame.draw.circle(layer, (*theme.ENERGY, 18), (int(radius * 1.5), int(radius * 1.5)), int(radius * pulse) + step * 4)
        surface.blit(layer, (center[0] - int(radius * 1.5), center[1] - int(radius * 1.5)))
    pygame.draw.circle(surface, (18, 32, 50), center, int(radius * pulse))
    pygame.draw.circle(surface, theme.ENERGY, center, int(radius * pulse), width=2)
    text(surface, view_model.energy_label or "-", center, theme.FONT_NUM, theme.ENERGY, bold=True, anchor="center")
    text(surface, "能量", (center[0], center[1] + radius + 14), theme.FONT_SMALL, theme.MUTED, anchor="center")
    if view_model.block:
        text(surface, f"格挡 {view_model.block}", (center[0], center[1] + radius + 32), theme.FONT_SMALL, theme.BLOCK, anchor="center")


def piles_panel(surface, view_model):
    piles = view_model.piles or {}
    if not piles:
        return
    rect = pygame.Rect(48, 252, 168, 108)
    if not draw_nine(surface, rect, assets.load("panel_frame"), 0.07):
        panel(surface, rect, theme.PANEL, theme.PANEL_EDGE, radius=12)
    text(surface, "牌堆", (rect.x + 14, rect.y + 10), theme.FONT_SMALL, theme.MUTED)
    rows = (("抽牌堆", piles.get("draw", 0), theme.ENERGY),
            ("废牌堆", piles.get("discard", 0), theme.MUTED),
            ("消耗堆", piles.get("exhaust", 0), (186, 140, 246)))
    row_y = rect.y + 34
    for label, value, colour in rows:
        text(surface, label, (rect.x + 14, row_y), theme.FONT_SMALL, theme.MUTED)
        text(surface, str(value), (rect.right - 16, row_y), theme.FONT_H2, colour, bold=True, anchor="topright")
        row_y += 26


def potion_slots(surface, view_model, layout):
    potions = getattr(view_model, "potions", None) or []
    slots = max(3, len(potions))
    top = 372
    for slot in range(slots):
        rect = pygame.Rect(48, top + slot * 58, 168, 50)
        potion = potions[slot] if slot < len(potions) else None
        usable = bool(potion) and potion.get("usable", True)
        hovered = usable and rect.collidepoint(pointer())
        if not draw_nine(surface, rect, assets.load("panel_frame"), 0.07):
            panel(
                surface, rect,
                (44, 34, 58) if potion else theme.PANEL,
                theme.ACCENT if hovered else theme.PANEL_EDGE,
                radius=12, width=2 if hovered else 1,
            )
        if hovered:
            pygame.draw.rect(surface, theme.ACCENT, rect, width=2, border_radius=12)
        if potion:
            text(surface, f"p{slot + 1} {potion.get('name', '')}", (rect.x + 12, rect.y + 8), theme.FONT_SMALL, theme.TEXT, bold=True)
            text(surface, (potion.get("desc") or "")[:12], (rect.x + 12, rect.y + 28), theme.FONT_SMALL, theme.MUTED)
            if usable:
                layout.button(rect, ("potion", slot + 1))
        else:
            text(surface, "空药水槽", (rect.x + 12, rect.y + 16), theme.FONT_SMALL, (86, 96, 122))


def end_turn_button(surface, layout):
    rect = pygame.Rect(theme.WIDTH - 214, theme.HEIGHT - 92, 190, 54)
    hovered = rect.collidepoint(pointer())
    button_art = assets.load("btn_hover" if hovered else "btn_normal")
    if not draw_nine(surface, rect, button_art, 0.07):
        panel(surface, rect, (62, 50, 24) if hovered else (34, 40, 58), theme.ACCENT if hovered else theme.PANEL_EDGE, radius=14)
    if hovered:
        glow(surface, rect, theme.ACCENT, radius=14, strength=3)
    text(surface, "结束回合  [E]", rect.center, theme.FONT_H2, theme.ACCENT if hovered else theme.TEXT, bold=True, anchor="center")
    layout.button(rect, ("end_turn", None))


def save_quit_button(surface, layout):
    """Secondary action tucked under the potion column: save to a slot, then return to the menu."""
    rect = pygame.Rect(48, 596, 168, 46)
    hovered = rect.collidepoint(pointer())
    if not draw_nine(surface, rect, assets.load("btn_hover" if hovered else "btn_normal"), 0.07):
        panel(surface, rect, theme.PANEL_LIGHT if hovered else theme.PANEL,
              theme.ACCENT if hovered else theme.PANEL_EDGE, radius=12, width=2 if hovered else 1)
    if hovered:
        glow(surface, rect, theme.ACCENT, radius=12, strength=2)
    text(surface, "保存并退出  [S]", rect.center, theme.FONT_SMALL,
         theme.ACCENT if hovered else theme.MUTED, bold=True, anchor="center")
    layout.button(rect, ("save_quit", None))



PORTRAIT_COLOURS = {
    "slime": (122, 206, 148), "toad": (140, 198, 110), "spider": (158, 118, 214),
    "thug": (198, 132, 108), "golem": (150, 142, 128), "shaman": (168, 128, 206),
    "archer": (204, 176, 116), "warden": (216, 156, 96), "hound": (206, 116, 116),
    "depth_lord": (196, 92, 140), "corrupted_bishop": (140, 120, 220),
}
PORTRAIT_SHAPE = {
    "slime": "round", "toad": "round", "spider": "round", "hound": "round",
    "thug": "block", "golem": "block", "warden": "block",
    "shaman": "diamond", "corrupted_bishop": "diamond", "depth_lord": "diamond",
    "archer": "triangle",
}
ELITE_IDS = {"warden", "hound"}
BOSS_IDS = {"depth_lord", "corrupted_bishop"}


def enemy_portrait(surface, center, def_id, radius=26, hurt=False) -> None:
    """Programmatic enemy art: a shape family per archetype plus two eyes, so foes read at a glance."""
    x, y = center
    key = def_id or ""
    body = PORTRAIT_COLOURS.get(key, (150, 160, 190))
    if hurt:
        body = tuple(min(255, channel + 60) for channel in body)
    dark = tuple(max(0, channel - 70) for channel in body)
    light = tuple(min(255, channel + 40) for channel in body)

    if key in BOSS_IDS or key in ELITE_IDS:
        ring = theme.BAD if key in BOSS_IDS else theme.ACCENT
        for step in range(3, 0, -1):
            layer = pygame.Surface((radius * 4, radius * 4), pygame.SRCALPHA)
            pygame.draw.circle(layer, (*ring, 16), (radius * 2, radius * 2), radius + step * 5, width=step + 1)
            surface.blit(layer, (x - radius * 2, y - radius * 2))

    shape = PORTRAIT_SHAPE.get(key, "round")
    if shape == "round":
        pygame.draw.circle(surface, body, (x, y), radius)
        pygame.draw.circle(surface, light, (x - radius // 3, y - radius // 3), radius // 2)
        pygame.draw.circle(surface, dark, (x, y + radius // 2), radius // 2)
    elif shape == "block":
        pygame.draw.rect(surface, body, pygame.Rect(x - radius, y - radius, radius * 2, radius * 2), border_radius=6)
        pygame.draw.rect(surface, light, pygame.Rect(x - radius + 3, y - radius + 3, radius * 2 - 6, radius // 2), border_radius=4)
        pygame.draw.rect(surface, dark, pygame.Rect(x - radius, y + radius // 2, radius * 2, radius // 2), border_radius=4)
    elif shape == "diamond":
        pygame.draw.polygon(surface, body, [(x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)])
        pygame.draw.polygon(surface, light, [(x, y - radius + 6), (x + radius - 8, y), (x, y - 4)])
    else:
        pygame.draw.polygon(surface, body, [(x, y - radius), (x + radius, y + radius), (x - radius, y + radius)])
        pygame.draw.polygon(surface, light, [(x, y - radius + 6), (x + radius - 10, y + radius - 4), (x, y + 2)])

    eye_y = y - radius // 4
    for offset in (-radius // 3, radius // 3):
        pygame.draw.circle(surface, (250, 250, 255), (x + offset, eye_y), max(3, radius // 5))
        pygame.draw.circle(surface, (20, 20, 26), (x + offset, eye_y), max(1, radius // 10))
    if key in BOSS_IDS:
        for offset in (-radius, radius):
            pygame.draw.line(surface, dark, (x + offset, y - radius // 2), (x + offset * 2, y - radius), 3)


def enemy_card(surface, enemy, rect, selected, flash, layout, shake=0.0, drop=False):
    if shake:
        rect = rect.move(int(math.sin(pygame.time.get_ticks() / 24) * 7 * shake), 0)
    if drop:
        glow(surface, rect, theme.GOOD, radius=16, strength=4)

    hovered = rect.collidepoint(pointer())
    shadow(surface, rect, radius=16, spread=6, alpha=80 if hovered or selected else 60)
    gradient_rect(surface, rect, theme.PANEL_LIGHT, (22, 26, 38), radius=16)
    top_highlight(surface, rect, radius=16, alpha=26, height=22)
    if flash:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        layer.fill((255, 96, 96, 70))
        surface.blit(layer, rect.topleft)
    rim = theme.ACCENT if selected else theme.PANEL_EDGE
    pygame.draw.rect(surface, rim, rect, width=2 if selected else 1, border_radius=16)
    if hovered and not selected:
        glow(surface, rect, theme.ACCENT, radius=16, strength=2)

    wide = rect.width >= 230
    text_area = max(96, rect.width - (104 if wide else 84))
    text_outlined(surface, f"{enemy.index}. {enemy.name}", (rect.x + 14, rect.y + 8), theme.FONT_H2, theme.TEXT)
    hp_rect = pygame.Rect(rect.x + 14, rect.y + 42, text_area, 15)
    bar(surface, hp_rect, enemy.hp / max(1, enemy.max_hp), theme.HP)
    if flash:
        highlight = pygame.Surface(hp_rect.size, pygame.SRCALPHA)
        highlight.fill((255, 240, 240, 110))
        surface.blit(highlight, hp_rect.topleft)
    text_outlined(surface, f"{enemy.hp}/{enemy.max_hp}", hp_rect.center, 11, (255, 255, 255), anchor="center")

    intent_rect = pygame.Rect(rect.x + 14, rect.y + 62, text_area, 28)
    panel(surface, intent_rect, (52, 38, 22), (132, 92, 44), radius=10)
    kind = intent_kind(enemy.intent)
    intent_art = assets.icon(kind, (22, 22))
    if intent_art is not None:
        surface.blit(intent_art, (intent_rect.x + 8, intent_rect.centery - 11))
    else:
        intent_icon(surface, (intent_rect.x + 18, intent_rect.centery), enemy.intent)
    tint = {"attack": theme.BAD, "attack_multi": theme.BAD, "block": theme.BLOCK, "debuff": (216, 140, 232)}.get(kind, theme.ACCENT)
    text(surface, enemy.intent, (intent_rect.x + 34, intent_rect.y + 7), theme.FONT_SMALL, tint, bold=True)

    cursor_x = rect.x + 14
    chip_y = rect.y + 96
    if enemy.block:
        cursor_x += chip(surface, (cursor_x, chip_y), f"格挡 {enemy.block}", theme.BLOCK, (30, 48, 78)) + 6
    if enemy.statuses and cursor_x < rect.x + 14 + text_area - 60:
        chip(surface, (cursor_x, chip_y), enemy.statuses, theme.TEXT, (64, 46, 84))

    radius = 27 if wide else 20
    base_size = 104 if wide else 84
    breath = base_size + (0, 2, 4, 2)[(pygame.time.get_ticks() // 240) % 4]
    portrait_size = (breath, breath)
    art = assets.enemy(enemy.def_id, portrait_size)
    art_center = (rect.centerx + (24 if wide else 6), rect.bottom - (radius + 18))
    if art is not None:
        blit_pos = (art_center[0] - portrait_size[0] // 2, art_center[1] - portrait_size[1] // 2)
        if flash:
            tinted = art.copy()
            tinted.fill((90, 30, 30, 0), special_flags=pygame.BLEND_RGBA_ADD)
            surface.blit(tinted, blit_pos)
        else:
            surface.blit(art, blit_pos)
    else:
        enemy_portrait(surface, art_center, enemy.def_id, radius=radius, hurt=flash)
    layout.enemies.append((rect, enemy.eid))


def enemy_layout(view_model) -> list:
    """Keep the row between the orb/piles column and the log panel, shrinking for 3 foes."""
    enemies = view_model.enemies
    if not enemies:
        return []
    count = len(enemies)
    width = theme.ENEMY_W if count <= 2 else 176
    gap = theme.ENEMY_GAP if count <= 2 else 10
    left_edge = 232
    right_edge = theme.LOG_RECT[0] - 12
    total = count * width + (count - 1) * gap
    start_x = left_edge + max(0, (right_edge - left_edge - total) // 2)
    return [
        (pygame.Rect(start_x + index * (width + gap), 178, width, theme.ENEMY_H), enemy)
        for index, enemy in enumerate(enemies)
    ]


def enemies_row(surface, view_model, flash_ids, layout, shake_map=None, drop_eid=None):
    for rect, enemy in enemy_layout(view_model):
        enemy_card(
            surface, enemy, rect,
            enemy.index == (view_model.hud or {}).get("target"),
            enemy.eid in flash_ids, layout,
            (shake_map or {}).get(enemy.eid, 0.0),
            drop=enemy.eid == drop_eid,
        )


def _card_body(size, kind):
    top = theme.KIND_TOP.get(kind, theme.PANEL)
    bottom = theme.KIND_BOTTOM.get(kind, (20, 24, 36))
    body = vertical_gradient(size, top, bottom).copy()
    mask = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=14)
    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return body


_painted_cache = {}


RARITY_EDGE = {
    "starter": (150, 160, 180),
    "common": (150, 160, 180),
    "uncommon": (96, 165, 250),
    "rare": (245, 181, 61),
}
KIND_ICON = {"攻击": "sword", "技能": "shield", "能力": "star"}
KIND_WORD = {"攻击": "攻击", "技能": "技能", "能力": "能力"}


def _paint_card(hand_card, size, hovered) -> pygame.Surface:
    """SVG-derived body + rarity frame + rasterised cost gem and type glyph, text drawn live."""
    rarity = getattr(hand_card, "rarity", "common")
    key = (
        hand_card.uid, hand_card.cost, hand_card.name, hand_card.kind, hand_card.desc,
        hand_card.playable, rarity, size, hovered,
    )
    cached = _painted_cache.get(key)
    if cached is not None:
        return cached

    surface = pygame.Surface(size, pygame.SRCALPHA)
    rect = surface.get_rect()
    kind = hand_card.kind

    body = assets.card_body(kind, size)
    if body is not None:
        surface.blit(body, (0, 0))
    else:
        gradient_rect(surface, rect, theme.KIND_TOP.get(kind, theme.PANEL), theme.KIND_BOTTOM.get(kind, (20, 24, 36)), radius=14)

    frame = assets.card_frame(rarity, size)
    if frame is not None:
        surface.blit(frame, (0, 0))
    else:
        pygame.draw.rect(surface, RARITY_EDGE.get(rarity, theme.PANEL_EDGE), rect, width=2, border_radius=14)

    # cost gem
    gem = assets.icon("cost_gem", (34, 34))
    if gem is not None:
        surface.blit(gem, (6, 4))
    else:
        pygame.draw.circle(surface, theme.ACCENT, (22, 21), 15, 2)
    text_outlined(surface, str(hand_card.cost), (22, 22), 20, (255, 246, 214), anchor="center")

    # name + type glyph
    text_outlined(surface, hand_card.name, (44, 10), theme.FONT_H2, theme.TEXT, bold=True)
    glyph_name = {"攻击": "sword", "技能": "shield", "能力": "star"}.get(kind, "star")
    glyph = assets.icon(glyph_name, (26, 26))
    if glyph is not None:
        surface.blit(glyph, (rect.width - 34, 8))
    else:
        icon(surface, (rect.width - 21, 21), glyph_name, RARITY_EDGE.get(rarity, theme.TEXT), size=8)

    # description over the art's own plate (asset already provides the dark panel at y=76..226)
    line_y = 84
    for line in wrap(hand_card.desc, theme.FONT_SMALL, rect.width - 34)[:7]:
        text(surface, line, (17, line_y), theme.FONT_SMALL, (240, 244, 252))
        line_y += 17

    if not hand_card.playable:
        text_outlined(surface, "能量不足", (rect.centerx, rect.height - 44), theme.FONT_SMALL, theme.BAD, anchor="center")
    text(surface, {"攻击": "攻击", "技能": "技能", "能力": "能力"}.get(kind, kind), (14, rect.height - 27), theme.FONT_SMALL, (214, 222, 238))
    text_outlined(surface, f"[{hand_card.index}]", (rect.width - 14, rect.height - 27), theme.FONT_SMALL, (232, 238, 250), anchor="topright")

    if len(_painted_cache) > 80:
        _painted_cache.clear()
    _painted_cache[key] = surface
    return surface


_glow_cache = {}


def _glow_variant(name, size, level):
    """4 pre-tinted copies instead of per-frame set_alpha on a shared surface."""
    key = (name, size, level)
    cached = _glow_cache.get(key)
    if cached is not None:
        return cached
    base = assets.scaled(name, size)
    if base is None:
        return None
    variant = base.copy()
    variant.set_alpha(80 + level * 30)
    if len(_glow_cache) > 120:
        _glow_cache.clear()
    _glow_cache[key] = variant
    return variant


def card(surface, hand_card, rect, hovered, dragging, layout, lift=0.0):

    if dragging:
        draw_rect = pygame.Rect(
            pointer()[0] - rect.width // 2,
            pointer()[1] - rect.height // 2,
            rect.width, rect.height,
        )
        painted = _paint_card(hand_card, rect.size, True)
    else:
        draw_rect = rect.move(0, -int(lift))
        painted = _paint_card(hand_card, rect.size, hovered)

    if hovered and not dragging:
        scale = 1.12
        painted = pygame.transform.rotozoom(painted, 0, scale)
        draw_rect = painted.get_rect(center=(rect.centerx, rect.centery + lift * 0.4))

    shadow(surface, draw_rect, radius=14, spread=8 if hovered or dragging else 5, alpha=120 if hovered else 70)
    surface.blit(painted, draw_rect.topleft)
    if hovered or dragging:
        glow(surface, draw_rect, theme.ACCENT, radius=14, strength=3)
    rarity = getattr(hand_card, "rarity", "common")
    glow_name = {"rare": "card_glow_rare", "uncommon": "card_glow_uncommon"}.get(rarity)
    if glow_name is None and hand_card.kind == "能力":
        glow_name = "card_glow_power"
    if glow_name is not None:
        level = (pygame.time.get_ticks() // 260) % 4
        glow_art = _glow_variant(glow_name, draw_rect.size, level)
        if glow_art is not None:
            surface.blit(glow_art, draw_rect.topleft)
    layout.cards.append((draw_rect, hand_card))
    return draw_rect


def hand(surface, view_model, hovered_index, dragging_index, layout):
    cards = view_model.hand
    if not cards:
        return
    available = theme.WIDTH - 48
    step = theme.CARD_W + theme.CARD_GAP
    total_width = len(cards) * theme.CARD_W + (len(cards) - 1) * theme.CARD_GAP
    if total_width > available and len(cards) > 1:
        step = max(48, (available - theme.CARD_W) // (len(cards) - 1))
        total_width = theme.CARD_W + step * (len(cards) - 1)
    start_x = (theme.WIDTH - total_width) // 2
    middle = (len(cards) - 1) / 2
    for position, hand_card in enumerate(cards):
        hovered = hovered_index == hand_card.index
        arc = abs(position - middle) * 7
        rect = pygame.Rect(
            start_x + position * step,
            int(theme.HAND_Y + arc),
            theme.CARD_W,
            theme.CARD_H,
        )
        lift = 26 + (10 if hovered else 0)
        card(surface, hand_card, rect, hovered, dragging_index == hand_card.index, layout, lift)


def _draw_log(surface, view_model, rect, title="战斗记录", limit=11):
    if not draw_nine(surface, rect, assets.load("panel_frame"), 0.10):
        panel(surface, rect, theme.PANEL, theme.PANEL_EDGE, radius=14)
    text(surface, title, (rect.x + 16, rect.y + 12), theme.FONT_SMALL, theme.MUTED)
    pygame.draw.line(surface, theme.PANEL_EDGE, (rect.x + 14, rect.y + 34), (rect.right - 14, rect.y + 34))
    colours = {"good": theme.GOOD, "bad": theme.BAD, "enemy": theme.ACCENT, "info": theme.TEXT}
    line_y = rect.y + 46
    for line in view_model.log[-limit:]:
        text(surface, line.text[:32], (rect.x + 16, line_y), theme.FONT_SMALL, colours.get(line.style, theme.TEXT))
        line_y += 19


def _dashed_line(surface, start, end, colour, dash=9, gap=7, width=2):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return
    steps = int(length // (dash + gap)) + 1
    for index in range(steps):
        t0 = (index * (dash + gap)) / length
        t1 = min(1.0, (index * (dash + gap) + dash) / length)
        pygame.draw.line(
            surface, colour,
            (start[0] + dx * t0, start[1] + dy * t0),
            (start[0] + dx * t1, start[1] + dy * t1),
            width,
        )


def combat(surface, view_model, hovered_index, dragging_index, flash_ids, shake_map=None) -> Layout:
    layout = Layout()
    background(surface)
    header(surface, view_model)
    energy_orb(surface, view_model)
    piles_panel(surface, view_model)
    potion_slots(surface, view_model, layout)
    end_turn_button(surface, layout)
    save_quit_button(surface, layout)

    drop_eid = None
    if dragging_index is not None:
        mouse = pointer()
        for rect, enemy in enemy_layout(view_model):
            if rect.collidepoint(mouse) and enemy.alive:
                drop_eid = enemy.eid
                break

    enemies_row(surface, view_model, flash_ids, layout, shake_map, drop_eid)
    _draw_log(surface, view_model, pygame.Rect(*theme.LOG_RECT))
    hand(surface, view_model, hovered_index, dragging_index, layout)
    if drop_eid:
        for rect, enemy in enemy_layout(view_model):
            if enemy.eid == drop_eid:
                _dashed_line(surface, pointer(), rect.center, theme.GOOD, width=3)
                break
    if view_model.target_prompt:
        text(surface, view_model.target_prompt, (48, 540), theme.FONT_SMALL, theme.ACCENT)

    return layout


def _price_of(choice) -> str:
    head = (choice.detail or "").split("·")[0].strip()
    return head if "金币" in head else ""


def choice_card(surface, choice, rect, hovered):
    """A selection rendered as a real card, so reward/shop screens match the hand."""
    payload = choice.card or {}
    kind = payload.get("type", "技能")
    rarity = payload.get("rarity", "common")
    body = assets.card_body(kind, rect.size)
    if body is not None:
        surface.blit(body, rect.topleft)
    else:
        surface.blit(_card_body(rect.size, kind), rect.topleft)
    frame = assets.card_frame("common" if rarity == "starter" else rarity, rect.size)
    if frame is not None:
        surface.blit(frame, rect.topleft)
    else:
        edge = theme.ACCENT if hovered else theme.KIND_EDGE.get(kind, theme.PANEL_EDGE)
        pygame.draw.rect(surface, edge, rect, width=2 if hovered else 1, border_radius=14)
    if hovered:
        glow(surface, rect, theme.ACCENT, radius=14, strength=3)
    glow_name = {"rare": "card_glow_rare", "uncommon": "card_glow_uncommon"}.get(rarity)
    if glow_name is None and kind == "能力":
        glow_name = "card_glow_power"
    if glow_name is not None:
        level = (pygame.time.get_ticks() // 260) % 4
        glow_art = _glow_variant(glow_name, rect.size, level)
        if glow_art is not None:
            surface.blit(glow_art, rect.topleft)

    text(surface, str(payload.get("cost", 0)), (rect.x + 16, rect.y + 8), 32, theme.ACCENT, bold=True)
    text(surface, payload.get("name", choice.label), (rect.x + 56, rect.y + 16), theme.FONT_H2, theme.TEXT, bold=True)
    text(surface, kind, (rect.x + 16, rect.y + 48), theme.FONT_SMALL, (222, 228, 240))
    pygame.draw.line(surface, theme.PANEL_EDGE, (rect.x + 12, rect.y + 72), (rect.right - 12, rect.y + 72))

    line_y = rect.y + 86
    for line in wrap(payload.get("desc", choice.detail), theme.FONT_SMALL, rect.width - 28)[:8]:
        text(surface, line, (rect.x + 14, line_y), theme.FONT_SMALL, (238, 242, 250))
        line_y += 18

    price = _price_of(choice)
    if price:
        chip(surface, (rect.x + 14, rect.bottom - 46), price, theme.GOLD, (58, 46, 18))
    text(surface, f"[{choice.index}]", (rect.centerx, rect.bottom - 22), theme.FONT_SMALL, (206, 214, 230), anchor="center")
    if not choice.enabled:
        veil = pygame.Surface(rect.size, pygame.SRCALPHA)
        veil.fill((8, 10, 16, 160))
        surface.blit(veil, rect.topleft)
        text(surface, "买不起", (rect.centerx, rect.centery), theme.FONT_H2, theme.BAD, bold=True, anchor="center")


PER_PAGE = 6
PER_PAGE_FLOW = 10


def choices(surface, view_model, page: int = 0) -> Layout:
    layout = Layout()
    background(surface)
    header(surface, view_model)

    card_choices = [choice for choice in view_model.choices if getattr(choice, "card", None)]
    action_choices = [choice for choice in view_model.choices if not getattr(choice, "card", None)]

    story = getattr(view_model, "story", None)
    story_bottom = 150
    if story:
        story_rect = pygame.Rect(48, 120, theme.LOG_RECT[0] - 48 - 12, 116)
        panel(surface, story_rect, theme.PANEL, theme.PANEL_EDGE, radius=14)
        text(surface, story.get("name", ""), (story_rect.x + 18, story_rect.y + 12), theme.FONT_H2, theme.ACCENT, bold=True)
        line_y = story_rect.y + 44
        for line in wrap(story.get("text", ""), theme.FONT_BODY, story_rect.width - 36)[:3]:
            text(surface, line, (story_rect.x + 18, line_y), theme.FONT_BODY, theme.TEXT)
            line_y += 24
        story_bottom = story_rect.bottom + 16

    pinned_kinds = {"leave", "cancel", "skip", "continue", "restart"}
    pinned = [choice for choice in action_choices if choice.kind in pinned_kinds]
    flow_all = [choice for choice in action_choices if choice.kind not in pinned_kinds]

    if card_choices:
        pages = max(1, (len(card_choices) + PER_PAGE - 1) // PER_PAGE)
    else:
        pages = max(1, (len(flow_all) + PER_PAGE_FLOW - 1) // PER_PAGE_FLOW)
    page = max(0, min(page, pages - 1))
    visible_cards = card_choices[page * PER_PAGE:(page + 1) * PER_PAGE]
    flowing = flow_all if card_choices else flow_all[page * PER_PAGE_FLOW:(page + 1) * PER_PAGE_FLOW]

    actions_top = story_bottom
    if visible_cards:
        width, height, gap = 176, 250, 22
        columns = min(3, len(visible_cards))
        rows = (len(visible_cards) + columns - 1) // columns
        total = columns * width + (columns - 1) * gap
        start_x = (theme.FIELD_W - total) // 2 + 24
        top = story_bottom
        for position, choice in enumerate(visible_cards):
            row, column = divmod(position, columns)
            rect = pygame.Rect(start_x + column * (width + gap), top + row * (height + 16), width, height)
            hovered = rect.collidepoint(pointer()) and choice.enabled
            shadow(surface, rect, radius=14, spread=6, alpha=115 if hovered else 60)
            choice_card(surface, choice, rect, hovered)
            if choice.enabled:
                layout.button(rect, ("choice", choice.index))
        actions_top = top + rows * (height + 16) + 14

    if pages > 1:
        nav_y = theme.HEIGHT - 112
        prev_rect = pygame.Rect(24, nav_y, 34, 34)
        next_rect = pygame.Rect(theme.FIELD_W - 2, nav_y, 34, 34)
        for rect, delta, symbol in ((prev_rect, -1, "<"), (next_rect, +1, ">")):
            active = 0 <= page + delta < pages
            panel(surface, rect, theme.PANEL_LIGHT if active else theme.PANEL, theme.PANEL_EDGE, radius=10)
            text(surface, symbol, rect.center, theme.FONT_H2, theme.TEXT if active else theme.MUTED, anchor="center")
            if active:
                layout.button(rect, ("page", delta))
        text(surface, f"{page + 1}/{pages}", ((prev_rect.centerx + next_rect.centerx) // 2, nav_y + 9),
             theme.FONT_SMALL, theme.MUTED, anchor="center")

    def draw_action(choice, rect):
        hovered = rect.collidepoint(pointer()) and choice.enabled
        shadow(surface, rect, radius=12, spread=5, alpha=90 if hovered else 45)
        panel(
            surface, rect,
            theme.PANEL_LIGHT if hovered else theme.PANEL,
            theme.ACCENT if hovered else theme.PANEL_EDGE,
            radius=12, width=2 if hovered else 1,
        )
        text(surface, f"[{choice.index}] {choice.label}", (rect.x + 14, rect.y + 6), theme.FONT_BODY, theme.TEXT, bold=True)
        text(surface, choice.detail[:38], (rect.x + 14, rect.y + 30), theme.FONT_SMALL, theme.MUTED)
        if choice.enabled:
            layout.button(rect, ("choice", choice.index))

    # flow list: two columns, paginated so long lists stay clickable
    column_width, row_height, gap = 360, 54, 10
    for position, choice in enumerate(flowing):
        row, column = divmod(position, 2)
        rect = pygame.Rect(48 + column * (column_width + gap), actions_top + row * (row_height + gap), column_width, row_height)
        if rect.bottom > theme.HEIGHT - 120:
            break
        draw_action(choice, rect)

    # pinned actions (cancel / leave / skip) always inside the window
    pinned_top = theme.HEIGHT - 66 - len(pinned) * 60
    for position, choice in enumerate(pinned):
        rect = pygame.Rect(820, pinned_top + position * 60, 428, 52)
        draw_action(choice, rect)

    log_rect = pygame.Rect(theme.LOG_RECT[0], theme.LOG_RECT[1], theme.LOG_RECT[2], max(120, pinned_top - theme.LOG_RECT[1] - 12))
    _draw_log(surface, view_model, log_rect, "记录", 12)
    text(surface, "点击卡牌/选项，或用数字键 1-9", (48, theme.HEIGHT - 56), theme.FONT_SMALL, theme.MUTED)
    return layout


def hud(surface, view_model, fps: int):
    rect = pygame.Rect(24, theme.HEIGHT - 30, theme.WIDTH - 48, 20)
    panel(surface, rect, (16, 19, 29), (30, 36, 52), radius=8)
    hud_data = view_model.hud or {}
    bits = [f"输入 {hud_data.get('input_mode', '?')}"]
    if hud_data.get("last_intent"):
        bits.append(f"意图 {hud_data['last_intent']}")
    if hud_data.get("needs_confirm"):
        bits.append(f"待确认 {hud_data['needs_confirm']}  (Y 确认 / C 取消)")
    if hud_data.get("message"):
        bits.append(str(hud_data["message"]))
    text(surface, "   |   ".join(bits)[:110], (rect.x + 12, rect.y + 2), theme.FONT_SMALL, theme.MUTED)
    text(surface, f"拖拽出牌 · 1-9 · T 换目标 · {fps} fps", (rect.right - 14, rect.y + 2), theme.FONT_SMALL, (96, 106, 130), anchor="topright")
