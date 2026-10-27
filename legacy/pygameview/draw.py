"""Drawing primitives: gradients, rounded panels, glow, cached text, vector icons."""

import math

import pygame

from . import theme

_text_cache = {}
_gradient_cache = {}


def vertical_gradient(size, top, bottom) -> pygame.Surface:
    key = ("v", size, top, bottom)
    if key in _gradient_cache:
        return _gradient_cache[key]
    width, height = size
    strip = pygame.Surface((1, max(1, height))).convert()
    for y in range(max(1, height)):
        ratio = y / max(1, height - 1)
        strip.set_at(
            (0, y),
            (
                int(top[0] + (bottom[0] - top[0]) * ratio),
                int(top[1] + (bottom[1] - top[1]) * ratio),
                int(top[2] + (bottom[2] - top[2]) * ratio),
            ),
        )
    scaled = pygame.transform.smoothscale(strip, (width, max(1, height)))
    _gradient_cache[key] = scaled
    return scaled


def gradient_rect(surface, rect, top, bottom, radius=14) -> None:
    key = ("r", rect.size, top, bottom, radius)
    cached = _gradient_cache.get(key)
    if cached is None:
        body = vertical_gradient(rect.size, top, bottom).convert_alpha()
        mask = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
        body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        cached = body
        _gradient_cache[key] = cached
    surface.blit(cached, rect.topleft)


def text(surface, value, xy, size=theme.FONT_BODY, color=theme.TEXT, bold=False, anchor="topleft"):
    key = (str(value), size, color, bold)
    rendered = _text_cache.get(key)
    if rendered is None:
        rendered = theme.font(size, bold).render(str(value), True, color)
        _text_cache[key] = rendered
        if len(_text_cache) > 1200:
            _text_cache.clear()
    rect = rendered.get_rect(**{anchor: xy})
    surface.blit(rendered, rect)
    return rect


def text_width(value, size=theme.FONT_BODY, bold=False) -> int:
    return theme.font(size, bold).size(str(value))[0]


def text_outlined(surface, value, xy, size=theme.FONT_BODY, color=theme.TEXT, outline=(0, 0, 0), bold=True, anchor="topleft"):
    key = ("o", str(value), size, color, outline, bold)
    rendered = _text_cache.get(key)
    if rendered is None:
        base = theme.font(size, bold).render(str(value), True, color)
        rim = theme.font(size, bold).render(str(value), True, outline)
        rendered = pygame.Surface((base.get_width() + 2, base.get_height() + 2), pygame.SRCALPHA)
        for offset in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (2, 2), (2, 0), (0, 2)):
            rendered.blit(rim, offset)
        rendered.blit(base, (1, 1))
        _text_cache[key] = rendered
    rect = rendered.get_rect(**{anchor: xy})
    surface.blit(rendered, rect)
    return rect


_nine_cache = {}


def nine_patch(size, asset, corner_ratio=0.13):
    """Scale one panel/button sprite to any size by stretching only its middle slices."""
    if asset is None:
        return None
    key = (size, id(asset), corner_ratio)
    cached = _nine_cache.get(key)
    if cached is not None:
        return cached

    width, height = size
    sw, sh = asset.get_size()
    c = max(4, min(int(min(sw, sh) * corner_ratio), sw // 2, sh // 2, width // 2, height // 2))
    out = pygame.Surface(size, pygame.SRCALPHA)

    src_x = ((0, c), (c, sw - 2 * c), (sw - c, c))
    src_y = ((0, c), (c, sh - 2 * c), (sh - c, c))
    dst_x = ((0, c), (c, width - 2 * c), (width - c, c))
    dst_y = ((0, c), (c, height - 2 * c), (height - c, c))

    for row, (sy, sh_src) in enumerate(src_y):
        dy, dh = dst_y[row]
        if sh_src <= 0 or dh <= 0:
            continue
        for col, (sx, sw_src) in enumerate(src_x):
            dx, dw = dst_x[col]
            if sw_src <= 0 or dw <= 0:
                continue
            piece = asset.subsurface(pygame.Rect(sx, sy, sw_src, sh_src))
            if piece.get_size() != (dw, dh):
                piece = pygame.transform.smoothscale(piece, (dw, dh))
            out.blit(piece, (dx, dy))

    if len(_nine_cache) > 40:
        _nine_cache.clear()
    _nine_cache[key] = out
    return out


def draw_nine(surface, rect, asset, corner_ratio=0.13):
    panel_surface = nine_patch(rect.size, asset, corner_ratio)
    if panel_surface is not None:
        surface.blit(panel_surface, rect.topleft)
        return True
    return False


def panel(surface, rect, fill=theme.PANEL, edge=theme.PANEL_EDGE, radius=14, width=1, alpha=None):
    if alpha is not None:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (*fill, alpha), layer.get_rect(), border_radius=radius)
        surface.blit(layer, rect.topleft)
    else:
        pygame.draw.rect(surface, fill, rect, border_radius=radius)
    if width:
        pygame.draw.rect(surface, edge, rect, width=width, border_radius=radius)


def top_highlight(surface, rect, radius=14, alpha=38, height=20) -> None:
    height = min(height, rect.height)
    layer = pygame.Surface((rect.width, height), pygame.SRCALPHA)
    pygame.draw.rect(
        layer, (255, 255, 255, alpha), layer.get_rect(),
        border_top_left_radius=radius, border_top_right_radius=radius,
    )
    surface.blit(layer, rect.topleft)


def glow(surface, rect, color, radius=14, strength=3):
    layer = pygame.Surface((rect.width + 24, rect.height + 24), pygame.SRCALPHA)
    for step in range(strength, 0, -1):
        alpha = int(70 / step)
        pygame.draw.rect(
            layer, (*color, alpha),
            layer.get_rect().inflate(-(strength - step) * 4, -(strength - step) * 4),
            width=1 + step, border_radius=radius + step,
        )
    surface.blit(layer, (rect.x - 12, rect.y - 12))


def shadow(surface, rect, radius=14, spread=6, alpha=90):
    layer = pygame.Surface((rect.width + spread * 2, rect.height + spread * 2), pygame.SRCALPHA)
    for step in range(spread, 0, -2):
        pygame.draw.rect(
            layer, (0, 0, 0, max(8, int(alpha / (step * 2 + 1)))),
            layer.get_rect().inflate(-step * 2, -step * 2), border_radius=radius + step,
        )
    surface.blit(layer, (rect.x - spread, rect.y - spread + 3))


def bar(surface, rect, ratio, color, background=(30, 36, 52), radius=None, highlight=True):
    radius = rect.height // 2 if radius is None else radius
    pygame.draw.rect(surface, background, rect, border_radius=radius)
    ratio = max(0.0, min(1.0, ratio))
    if ratio > 0:
        filled = rect.copy()
        filled.width = max(rect.height, int(rect.width * ratio))
        pygame.draw.rect(surface, color, filled, border_radius=radius)
        if highlight and filled.height >= 6:
            gloss = pygame.Surface((filled.width, max(2, filled.height // 2)), pygame.SRCALPHA)
            pygame.draw.rect(gloss, (255, 255, 255, 38), gloss.get_rect(), border_radius=radius)
            surface.blit(gloss, filled.topleft)
    pygame.draw.rect(surface, (18, 22, 34), rect, width=1, border_radius=radius)


def chip(surface, xy, label, colour=theme.TEXT, bg=(44, 52, 72)):
    width = text_width(label, theme.FONT_SMALL) + 16
    rect = pygame.Rect(xy[0], xy[1], width, 20)
    pygame.draw.rect(surface, bg, rect, border_radius=10)
    pygame.draw.rect(surface, (255, 255, 255, 26), rect, width=1, border_radius=10)
    text(surface, label, (rect.centerx, rect.centery), theme.FONT_SMALL, colour, anchor="center")
    return width


def icon(surface, center, kind, colour=None, size=12, filled=True) -> None:
    colour = colour or theme.TEXT
    x, y = center
    s = size
    if kind == "sword":
        pygame.draw.polygon(surface, colour, [(x - s, y - s), (x + s * 0.2, y + s * 0.2), (x - s * 0.2, y + s * 0.6)])
        pygame.draw.line(surface, colour, (x - s * 0.9, y + s * 0.9), (x - s * 0.2, y + s * 0.2), max(2, s // 3))
    elif kind == "shield":
        pygame.draw.polygon(
            surface, colour,
            [(x - s, y - s), (x + s, y - s), (x + s, y), (x, y + s), (x - s, y)],
            width=0 if filled else 2,
        )
    elif kind == "orb":
        pygame.draw.circle(surface, colour, (x, y), s, 0 if filled else 2)
    elif kind == "coin":
        pygame.draw.circle(surface, colour, (x, y), s, 0 if filled else 2)
        pygame.draw.circle(surface, (255, 255, 255), (x, y), max(1, s // 3))
    elif kind == "heart":
        pygame.draw.circle(surface, colour, (x - s // 2, y - s // 3), max(2, s // 2))
        pygame.draw.circle(surface, colour, (x + s // 2, y - s // 3), max(2, s // 2))
        pygame.draw.polygon(surface, colour, [(x - s, y - s // 6), (x + s, y - s // 6), (x, y + s)])
    elif kind == "flask":
        pygame.draw.polygon(surface, colour, [
            (x - s // 2, y - s), (x + s // 2, y - s), (x + s // 2, y - s // 3),
            (x + s, y + s), (x - s, y + s), (x - s // 2, y - s // 3),
        ])
        pygame.draw.line(surface, (0, 0, 0), (x - s // 2, y - s), (x + s // 2, y - s), 2)
    elif kind == "skull":
        pygame.draw.circle(surface, colour, (x, y - s // 3), s)
        pygame.draw.rect(surface, colour, pygame.Rect(x - s // 2, y + s // 2, s, max(2, s // 2)), border_radius=2)
        pygame.draw.circle(surface, (0, 0, 0), (x - s // 3, y - s // 3), max(1, s // 3))
        pygame.draw.circle(surface, (0, 0, 0), (x + s // 3, y - s // 3), max(1, s // 3))
    elif kind == "star":
        points = []
        for index in range(10):
            angle = -1.5708 + index * 0.6283
            radius = s if index % 2 == 0 else s * 0.45
            points.append((x + radius * math.cos(angle), y + radius * math.sin(angle)))
        pygame.draw.polygon(surface, colour, points)
    else:
        pygame.draw.circle(surface, colour, (x, y), s, 2)


def intent_kind(label) -> str:
    """Classify an enemy intent label without drawing anything."""
    text = str(label or "")
    if text.startswith("攻击"):
        return "attack_multi" if "×" in text else "attack"
    if text.startswith("防御"):
        return "block"
    if text.startswith("削弱"):
        return "debuff"
    if text.startswith("强化"):
        return "buff"
    return "unknown"


def intent_icon(surface, center, label, colour=None) -> str:
    colour = colour or theme.ACCENT
    x, y = center
    label = str(label or "")
    if label.startswith("攻击"):
        if "×" in label:
            for offset in (-7, 0, 7):
                pygame.draw.polygon(surface, colour, [(x - 10, y + offset - 5), (x + 4, y + offset), (x - 10, y + offset + 5)])
            return "attack_multi"
        pygame.draw.polygon(surface, colour, [(x - 10, y - 8), (x + 9, y), (x - 10, y + 8)])
        pygame.draw.rect(surface, colour, pygame.Rect(x - 13, y - 2, 4, 4))
        return "attack"
    if label.startswith("防御"):
        pygame.draw.polygon(
            surface, colour,
            [(x - 9, y - 8), (x + 9, y - 8), (x + 9, y + 1), (x, y + 10), (x - 9, y + 1)],
            width=2,
        )
        return "block"
    if label.startswith("削弱"):
        pygame.draw.circle(surface, colour, (x, y), 8, 2)
        pygame.draw.line(surface, colour, (x, y - 4), (x, y + 4), 2)
        pygame.draw.circle(surface, colour, (x, y + 6), 2)
        return "debuff"
    if label.startswith("强化"):
        pygame.draw.polygon(surface, colour, [(x, y - 9), (x + 8, y + 2), (x - 8, y + 2)], width=2)
        pygame.draw.line(surface, colour, (x, y + 2), (x, y + 9), 2)
        return "buff"
    pygame.draw.circle(surface, colour, (x, y), 6, 2)
    return "unknown"


LINE_START_FORBIDDEN = "，。、；：）」』】！？%"


def wrap(value, size, max_width) -> list:
    """Character-wise wrapping: Chinese has no spaces, so measuring per glyph is the only honest way."""
    lines, current = [], ""
    for char in str(value):
        if char == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + char
        if text_width(trial, size) <= max_width or not current:
            current = trial
            continue
        if char in LINE_START_FORBIDDEN and len(current) > 1:
            lines.append(current[:-1])
            current = current[-1] + char
        else:
            lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines
