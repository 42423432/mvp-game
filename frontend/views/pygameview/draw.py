"""Drawing primitives: gradients, rounded panels, glow, cached text."""

import pygame

from . import theme

_text_cache = {}
_gradient_cache = {}


def vertical_gradient(size, top, bottom) -> pygame.Surface:
    key = (size, top, bottom)
    if key in _gradient_cache:
        return _gradient_cache[key]
    width, height = size
    surface = pygame.Surface((1, height)).convert()
    for y in range(height):
        ratio = y / max(1, height - 1)
        surface.set_at(
            (0, y),
            (
                int(top[0] + (bottom[0] - top[0]) * ratio),
                int(top[1] + (bottom[1] - top[1]) * ratio),
                int(top[2] + (bottom[2] - top[2]) * ratio),
            ),
        )
    scaled = pygame.transform.smoothscale(surface, (width, height))
    _gradient_cache[key] = scaled
    return scaled


def text(surface, value, xy, size=theme.FONT_BODY, color=theme.TEXT, bold=False, anchor="topleft"):
    key = (str(value), size, color, bold)
    rendered = _text_cache.get(key)
    if rendered is None:
        rendered = theme.font(size, bold).render(str(value), True, color)
        _text_cache[key] = rendered
        if len(_text_cache) > 900:
            _text_cache.clear()
    rect = rendered.get_rect(**{anchor: xy})
    surface.blit(rendered, rect)
    return rect


def text_width(value, size=theme.FONT_BODY, bold=False) -> int:
    return theme.font(size, bold).size(str(value))[0]


def panel(surface, rect, fill=theme.PANEL, edge=theme.PANEL_EDGE, radius=14, width=1, alpha=None):
    target = surface
    if alpha is not None:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        colour = (*fill, alpha)
        pygame.draw.rect(layer, colour, layer.get_rect(), border_radius=radius)
        surface.blit(layer, rect.topleft)
    else:
        pygame.draw.rect(target, fill, rect, border_radius=radius)
    if width:
        pygame.draw.rect(target, edge, rect, width=width, border_radius=radius)


def shadow(surface, rect, radius=14, spread=6, alpha=90):
    layer = pygame.Surface((rect.width + spread * 2, rect.height + spread * 2), pygame.SRCALPHA)
    for step in range(spread, 0, -2):
        pygame.draw.rect(
            layer,
            (0, 0, 0, max(8, int(alpha / (step * 2 + 1)))),
            layer.get_rect().inflate(-step * 2, -step * 2),
            border_radius=radius + step,
        )
    surface.blit(layer, (rect.x - spread, rect.y - spread + 3))


def glow(surface, rect, color, radius=14, strength=3):
    layer = pygame.Surface((rect.width + 24, rect.height + 24), pygame.SRCALPHA)
    for step in range(strength, 0, -1):
        alpha = int(70 / step)
        pygame.draw.rect(
            layer,
            (*color, alpha),
            layer.get_rect().inflate(-(strength - step) * 4, -(strength - step) * 4),
            width=1 + step,
            border_radius=radius + step,
        )
    surface.blit(layer, (rect.x - 12, rect.y - 12))


def bar(surface, rect, ratio, color, background=(30, 36, 52), radius=None):
    radius = rect.height // 2 if radius is None else radius
    pygame.draw.rect(surface, background, rect, border_radius=radius)
    ratio = max(0.0, min(1.0, ratio))
    if ratio > 0:
        filled = rect.copy()
        filled.width = max(rect.height, int(rect.width * ratio))
        pygame.draw.rect(surface, color, filled, border_radius=radius)
    pygame.draw.rect(surface, (18, 22, 34), rect, width=1, border_radius=radius)


def chip(surface, xy, label, colour=theme.TEXT, bg=(44, 52, 72)):
    width = text_width(label, theme.FONT_SMALL) + 16
    rect = pygame.Rect(xy[0], xy[1], width, 20)
    pygame.draw.rect(surface, bg, rect, border_radius=10)
    text(surface, label, (rect.centerx, rect.centery), theme.FONT_SMALL, colour, anchor="center")
    return width


def intent_icon(surface, center, label, colour=None) -> str:
    """Geometric icon for an enemy intent; returns the kind so callers can colour text."""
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
            # hanging punctuation: drop the last glyph to the next line so the width stays legal
            lines.append(current[:-1])
            current = current[-1] + char
        else:
            lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines
