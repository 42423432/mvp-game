"""Generate the SVG art sources, then the game rasterises them with assets/render.mjs.

SVG is the editable source of truth (gradients, strokes, glow). Text is never baked into the
art: the game renders text itself so it can switch language and font size.
"""

import math
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SVG_DIR = ROOT / "assets" / "svg"

CARD_W, CARD_H = 200, 280

KINDS = {
    "attack": {"top": "#c0392b", "mid": "#7b1f1f", "bottom": "#3d1013", "edge": "#f08a7a", "bar": "#e05a4a"},
    "skill": {"top": "#2f6fb5", "mid": "#1b3f6d", "bottom": "#0c1c33", "edge": "#7fb6f0", "bar": "#4a90d9"},
    "power": {"top": "#7b4bb5", "mid": "#3f2461", "bottom": "#1c1030", "edge": "#b892f0", "bar": "#9a6ee0"},
}

RARITY = {
    "common": {"stroke": "#8b7a60", "width": 3, "accent": None},
    "uncommon": {"stroke": "#b9a484", "width": 4, "accent": "#e6d8bc"},
    "rare": {"stroke": "#f0b429", "width": 4, "accent": "#fff1c9"},
}


def _noise(seed: str, count: int) -> list:
    """Deterministic pseudo-random stream: rebuilds of the art must be byte-stable."""
    state = sum(ord(ch) * (index + 7) for index, ch in enumerate(seed)) & 0x7FFFFFFF or 1
    values = []
    for _ in range(count):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        values.append(state / 0x7FFFFFFF)
    return values


def _speckle(seed: str, count: int, width: int, height: int) -> str:
    dots = []
    for index, value in enumerate(_noise(seed, count)):
        x = 4.0 + value * (width - 8)
        y = 4.0 + ((value * 7919.0) % 1.0) * (height - 8)
        radius = 0.45 + ((value * 131.0) % 1.0) * 0.85
        if index % 3:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}" fill="#ffffff" fill-opacity="0.05"/>')
        else:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}" fill="#000000" fill-opacity="0.07"/>')
    return "".join(dots)


def _scratches(seed: str, count: int, width: int, height: int) -> str:
    marks = []
    values = _noise(seed, count * 4)
    for index in range(count):
        x0 = 8.0 + values[index * 4] * (width - 24)
        y0 = 8.0 + values[index * 4 + 1] * (height - 24)
        length = 6.0 + values[index * 4 + 2] * 18.0
        slope = (values[index * 4 + 3] - 0.5) * 6.0
        marks.append(
            f'<path d="M{x0:.1f} {y0:.1f} L{x0 + length:.1f} {y0 + slope:.1f}" '
            f'stroke="#ffffff" stroke-opacity="0.045" stroke-width="0.8" stroke-linecap="round"/>'
        )
    return "".join(marks)


# Watermark engraved into the description well. Text is drawn on top by the view, so every
# stroke here stays at low opacity to keep the copy readable.
EMBLEM = {
    "attack": (
        '<path d="M44 94 L152 202" stroke="{e}" stroke-width="13" stroke-linecap="round" stroke-opacity="0.13"/>'
        '<path d="M156 94 L48 202" stroke="{e}" stroke-width="13" stroke-linecap="round" stroke-opacity="0.13"/>'
        '<path d="M100 80 L114 100 L100 120 L86 100 Z" fill="{e}" fill-opacity="0.11"/>'
        '<circle cx="100" cy="150" r="58" fill="none" stroke="{e}" stroke-width="2.5" stroke-opacity="0.08"/>'
    ),
    "skill": (
        '<path d="M100 74 L152 96 V148 C152 180 128 199 100 210 C72 199 48 180 48 148 V96 Z"'
        ' fill="none" stroke="{e}" stroke-width="9" stroke-opacity="0.12"/>'
        '<circle cx="100" cy="146" r="24" fill="none" stroke="{e}" stroke-width="5" stroke-opacity="0.10"/>'
        '<path d="M76 146 L100 158 L124 146" fill="none" stroke="{e}" stroke-width="3" stroke-opacity="0.09"/>'
        '<path d="M100 104 L110 118 L100 132 L90 118 Z" fill="{e}" fill-opacity="0.09"/>'
    ),
    "power": (
        '<path d="M100 72 L158 150 L100 228 L42 150 Z" fill="none" stroke="{e}" stroke-width="7" stroke-opacity="0.12"/>'
        '<circle cx="100" cy="150" r="28" fill="none" stroke="{e}" stroke-width="4" stroke-opacity="0.10"/>'
        '<path d="M100 72 V228 M42 150 H158" stroke="{e}" stroke-width="2.5" stroke-opacity="0.07"/>'
        '<circle cx="100" cy="150" r="7" fill="{e}" fill-opacity="0.10"/>'
    ),
}


def card_body(kind: str) -> str:
    palette = KINDS[kind]
    speckle = _speckle(f"body-{kind}", 46, CARD_W, CARD_H)
    scratches = _scratches(f"scratch-{kind}", 7, CARD_W, CARD_H)
    emblem = EMBLEM[kind].format(e=palette["edge"])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" viewBox="0 0 {CARD_W} {CARD_H}">
  <defs>
    <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{palette['top']}"/>
      <stop offset="0.42" stop-color="{palette['mid']}"/>
      <stop offset="1" stop-color="{palette['bottom']}"/>
    </linearGradient>
    <linearGradient id="plate" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#000000" stop-opacity="0.30"/>
      <stop offset="0.35" stop-color="#000000" stop-opacity="0.16"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0.34"/>
    </linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.11"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="wellTop" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#000000" stop-opacity="0.40"/>
      <stop offset="0.30" stop-color="#000000" stop-opacity="0.06"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="rim" cx="0.26" cy="0.06" r="0.85">
      <stop offset="0" stop-color="{palette['edge']}" stop-opacity="0.15"/>
      <stop offset="1" stop-color="{palette['edge']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{palette['bar']}" stop-opacity="0.72"/>
      <stop offset="1" stop-color="{palette['mid']}" stop-opacity="0.62"/>
    </linearGradient>
    <linearGradient id="rule" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{palette['edge']}" stop-opacity="0"/>
      <stop offset="0.5" stop-color="{palette['edge']}" stop-opacity="0.62"/>
      <stop offset="1" stop-color="{palette['edge']}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="url(#body)"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="#000000" fill-opacity="0.15"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="url(#rim)"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="72" rx="15" fill="url(#gloss)"/>

  <rect x="5" y="5" width="{CARD_W - 10}" height="67" rx="11" fill="url(#plate)"/>
  <path d="M10 70 H{CARD_W - 10}" stroke="#000000" stroke-opacity="0.22" stroke-width="1"/>
  <path d="M10 9 H{CARD_W - 10}" stroke="#ffffff" stroke-opacity="0.10" stroke-width="1"/>
  <path d="M9 14 L16 20 L9 26" fill="none" stroke="{palette['edge']}" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>
  <path d="M{CARD_W - 9} 14 L{CARD_W - 16} 20 L{CARD_W - 9} 26" fill="none" stroke="{palette['edge']}" stroke-opacity="0.34" stroke-width="1.6" stroke-linecap="round"/>

  <rect x="8" y="76" width="{CARD_W - 16}" height="150" rx="9" fill="#070a11" fill-opacity="0.52"/>
  <g>{emblem}</g>
  <rect x="8" y="76" width="{CARD_W - 16}" height="150" rx="9" fill="url(#wellTop)"/>
  {speckle}
  {scratches}
  <rect x="8" y="76" width="{CARD_W - 16}" height="150" rx="9" fill="none" stroke="#000000" stroke-opacity="0.45" stroke-width="2"/>
  <rect x="9.5" y="77.5" width="{CARD_W - 19}" height="147" rx="8" fill="none" stroke="#ffffff" stroke-opacity="0.09"/>

  <path d="M14 234 H{CARD_W - 14}" stroke="url(#rule)" stroke-width="1.6"/>
  <path d="M100 230 L104 234 L100 238 L96 234 Z" fill="{palette['edge']}" fill-opacity="0.55"/>

  <rect x="6" y="{CARD_H - 22}" width="{CARD_W - 12}" height="14" rx="7" fill="url(#bar)"/>
  <rect x="7" y="{CARD_H - 21}" width="{CARD_W - 14}" height="5" rx="2.5" fill="#ffffff" fill-opacity="0.13"/>
  <circle cx="11" cy="{CARD_H - 15}" r="2.2" fill="#ffffff" fill-opacity="0.28"/>
  <circle cx="{CARD_W - 11}" cy="{CARD_H - 15}" r="2.2" fill="#ffffff" fill-opacity="0.28"/>

  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="#ffffff" stroke-opacity="0.13"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="#000000" stroke-opacity="0.45" stroke-width="3"/>
</svg>
'''


CARD_CORNERS = ((13, 13, 1, 1), (CARD_W - 13, 13, -1, 1), (13, CARD_H - 13, 1, -1), (CARD_W - 13, CARD_H - 13, -1, -1))


def _filigree(spec: dict, length: int, inset: int, curl: bool) -> str:
    """Corner ornament shared by the uncommon and rare frames."""
    accent = spec["accent"]
    parts = []
    for cx, cy, sx, sy in CARD_CORNERS:
        x = cx + inset * sx
        y = cy + inset * sy
        parts.append(
            f'<path d="M{x} {y + length * sy} L{x} {y} L{x + length * sx} {y}" fill="none" '
            f'stroke="{accent}" stroke-width="2.4" stroke-linecap="round" stroke-opacity="0.9"/>'
        )
        if curl:
            parts.append(
                f'<path d="M{x + 7 * sx} {y + 15 * sy} Q{x + 7 * sx} {y + 7 * sy} {x + 15 * sx} {y + 7 * sy}" '
                f'fill="none" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-opacity="0.7"/>'
            )
            parts.append(
                f'<circle cx="{x + 3 * sx}" cy="{y + 3 * sy}" r="2.1" fill="{accent}" fill-opacity="0.85"/>'
            )
    return "".join(parts)


def card_frame(rarity: str) -> str:
    spec = RARITY[rarity]
    if rarity == "common":
        inner = f'<rect x="5.5" y="5.5" width="{CARD_W - 11}" height="{CARD_H - 11}" rx="12.5" fill="none" stroke="{spec["stroke"]}" stroke-opacity="0.55" stroke-width="1.4"/>'
        ornaments = ""
        gem = ""
    elif rarity == "uncommon":
        inner = (
            f'<rect x="5.5" y="5.5" width="{CARD_W - 11}" height="{CARD_H - 11}" rx="12.5" fill="none" stroke="{spec["accent"]}" stroke-opacity="0.55" stroke-width="1.4"/>'
            f'<rect x="9" y="9" width="{CARD_W - 18}" height="{CARD_H - 18}" rx="10" fill="none" stroke="{spec["accent"]}" stroke-opacity="0.26" stroke-width="1"/>'
        )
        ornaments = _filigree(spec, 14, 0, False)
        gem = f'<circle cx="{CARD_W / 2}" cy="1.5" r="3.4" fill="{spec["accent"]}" fill-opacity="0.95"/>'
    else:
        inner = (
            f'<rect x="5.5" y="5.5" width="{CARD_W - 11}" height="{CARD_H - 11}" rx="12.5" fill="none" stroke="{spec["accent"]}" stroke-opacity="0.85" stroke-width="1.8"/>'
            f'<rect x="9.5" y="9.5" width="{CARD_W - 19}" height="{CARD_H - 19}" rx="9.5" fill="none" stroke="{spec["accent"]}" stroke-opacity="0.34" stroke-width="1"/>'
            f'<path d="M{CARD_W / 2 - 26} 3 H{CARD_W / 2 + 26}" stroke="{spec["accent"]}" stroke-opacity="0.75" stroke-width="2"/>'
        )
        ornaments = _filigree(spec, 17, 0, True)
        gem = (
            f'<path d="M{CARD_W / 2} -1 L{CARD_W / 2 + 6} 6 L{CARD_W / 2} 13 L{CARD_W / 2 - 6} 6 Z" '
            f'fill="{spec["accent"]}" fill-opacity="0.95"/>'
            f'<path d="M{CARD_W / 2} 1.5 L{CARD_W / 2 + 3.6} 6 L{CARD_W / 2} 10.5 L{CARD_W / 2 - 3.6} 6 Z" '
            f'fill="#fff8e2" fill-opacity="0.9"/>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" viewBox="0 0 {CARD_W} {CARD_H}">
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="{spec['stroke']}" stroke-width="{spec['width']}"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="#ffffff" stroke-opacity="0.18" stroke-width="1"/>
  {inner}{ornaments}{gem}
</svg>
'''


def cost_gem() -> str:
    return '''<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44" viewBox="0 0 44 44">
  <defs>
    <radialGradient id="gem" cx="0.34" cy="0.28" r="0.85">
      <stop offset="0" stop-color="#fff4cf"/>
      <stop offset="0.5" stop-color="#f0b429"/>
      <stop offset="1" stop-color="#7a4f04"/>
    </radialGradient>
  </defs>
  <circle cx="22" cy="23" r="18" fill="#000000" fill-opacity="0.45"/>
  <circle cx="22" cy="21" r="18" fill="url(#gem)" stroke="#3a2400" stroke-width="2"/>
  <path d="M13 15 A13 11 0 0 1 25 9" fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="3" stroke-linecap="round"/>
</svg>
'''


ICONS = {
    "sword": '<path d="M7 25 L22 10 L25 7 L25 12 L12 25 Z" fill="{c}"/><path d="M5 27 L9 23" stroke="{c}" stroke-width="3" stroke-linecap="round"/><path d="M14 18 L18 22" stroke="#0b0d14" stroke-opacity="0.5" stroke-width="2"/>',
    "shield": '<path d="M16 4 L27 8 V17 C27 23 22 27 16 29 C10 27 5 23 5 17 V8 Z" fill="{c}"/><path d="M16 9 V24" stroke="#0b0d14" stroke-opacity="0.35" stroke-width="2"/>',
    "star": '<path d="M16 3 L19.6 12.2 L29 12.6 L21.6 18.4 L24.2 27.6 L16 22.2 L7.8 27.6 L10.4 18.4 L3 12.6 L12.4 12.2 Z" fill="{c}"/>',
    "attack": '<path d="M4 8 L29 16 L4 24 L9 16 Z" fill="{c}"/>',
    "attack_multi": '<path d="M2 6 L11 10 L2 14 Z" fill="{c}"/><path d="M12 10 L21 14 L12 18 Z" fill="{c}"/><path d="M22 14 L31 18 L22 22 Z" fill="{c}"/>',
    "block": '<path d="M16 3 L28 8 V17 C28 24 22 28 16 30 C10 28 4 24 4 17 V8 Z" fill="none" stroke="{c}" stroke-width="3"/>',
    "debuff": '<circle cx="16" cy="13" r="9" fill="none" stroke="{c}" stroke-width="2.5"/><path d="M16 9 V15" stroke="{c}" stroke-width="3" stroke-linecap="round"/><circle cx="16" cy="19" r="1.8" fill="{c}"/><path d="M8 26 L24 26" stroke="{c}" stroke-width="2" stroke-opacity="0.6"/>',
    "buff": '<path d="M16 4 L27 17 H20 V28 H12 V17 H5 Z" fill="{c}"/>',
    "coin": '<circle cx="16" cy="16" r="12" fill="{c}" stroke="#5a3f00" stroke-width="2"/><circle cx="16" cy="16" r="6" fill="none" stroke="#7a5a08" stroke-width="2" stroke-opacity="0.7"/>',
    "heart": '<path d="M16 28 C4 20 3 11 9 8 C13 6 16 10 16 12 C16 10 19 6 23 8 C29 11 28 20 16 28 Z" fill="{c}"/>',
    "potion": '<path d="M12 4 H20 V11 L26 24 C27 27 24 29 16 29 C8 29 5 27 6 24 L12 11 Z" fill="{c}" stroke="#00000055" stroke-width="1.5"/><rect x="11" y="3" width="10" height="4" rx="2" fill="#d9dee8"/>',
    "draw": '<rect x="4" y="8" width="16" height="20" rx="3" fill="{c}" fill-opacity="0.85"/><rect x="11" y="4" width="16" height="20" rx="3" fill="{c}" stroke="#0b0d14" stroke-width="1.5"/>',
}

ICON_COLOURS = {
    "sword": "#f4d9a0", "shield": "#a9d4ff", "star": "#e8d0ff",
    "attack": "#ff8a72", "attack_multi": "#ff8a72", "block": "#8fc4ff",
    "debuff": "#d89ae8", "buff": "#ffd166", "coin": "#f0b429",
    "heart": "#ef4444", "potion": "#7ee0c0", "draw": "#a9b6cc",
}


def icon_svg(name: str) -> str:
    body = ICONS[name].format(c=ICON_COLOURS.get(name, "#e9eef8"))
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">{body}</svg>'


ENEMY_STYLE = {
    "slime": {"body": "#6fcf95", "dark": "#2c6344", "light": "#c6f7da", "eye": "#0e141b"},
    "toad": {"body": "#8cc46e", "dark": "#41682c", "light": "#d6f0bd", "eye": "#0e141b"},
    "spider": {"body": "#9d78d4", "dark": "#4d3272", "light": "#dcc4f7", "eye": "#ff5f6d"},
    "thug": {"body": "#c07a5f", "dark": "#5d3222", "light": "#f0bd9f", "eye": "#ffd166"},
    "golem": {"body": "#948c7e", "dark": "#4a4438", "light": "#d5cec0", "eye": "#7dd3fc"},
    "warden": {"body": "#d0913f", "dark": "#6b4310", "light": "#ffd79a", "eye": "#ff9f43"},
    "shaman": {"body": "#a37fd0", "dark": "#503272", "light": "#ddc4f7", "eye": "#7ef0d0"},
    "archer": {"body": "#c3a86b", "dark": "#6a5527", "light": "#f2dfae", "eye": "#ffe08a"},
    "hound": {"body": "#cc6a6a", "dark": "#6b2b2b", "light": "#ffb3ab", "eye": "#ff4d4d"},
    "corrupted_bishop": {"body": "#8b74de", "dark": "#3f2f7d", "light": "#cdbdfb", "eye": "#c4b5fd"},
    "depth_lord": {"body": "#c2477f", "dark": "#65203f", "light": "#ffa8c8", "eye": "#ffe066"},
}

# Each entry draws one creature on the 128x128 grid (ground line y=113).
# Placeholders: {b} body, {d} dark, {l} rim light, {e} eye/emissive.
PARTS = {
    "slime": """
  <path d="M64 12 C98 12 120 40 121 74 C122 100 110 120 96 126 C84 131 74 124 64 124 C52 124 40 131 30 126 C16 119 8 100 9 74 C10 40 30 12 64 12 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.85" stroke-width="3"/>
  <path d="M24 62 C30 34 46 18 64 14" fill="none" stroke="{l}" stroke-opacity="0.6" stroke-width="3.4" stroke-linecap="round"/>
  <circle cx="40" cy="52" r="11" fill="{l}" fill-opacity="0.13"/>
  <circle cx="98" cy="46" r="7" fill="{l}" fill-opacity="0.17"/>
  <circle cx="86" cy="96" r="5" fill="{l}" fill-opacity="0.12"/>
  <circle cx="46" cy="70" r="11" fill="{e}" fill-opacity="0.3"/>
  <circle cx="84" cy="68" r="10" fill="{e}" fill-opacity="0.3"/>
  <ellipse cx="46" cy="70" rx="6" ry="8" fill="{l}"/>
  <ellipse cx="84" cy="68" rx="5.6" ry="7.4" fill="{l}"/>
  <ellipse cx="46" cy="70" rx="2.4" ry="6" fill="#0a0e14"/>
  <ellipse cx="84" cy="68" rx="2.2" ry="5.4" fill="#0a0e14"/>
  <path d="M54 100 Q64 108 74 100" fill="none" stroke="{l}" stroke-opacity="0.3" stroke-width="3" stroke-linecap="round"/>
""",
    "toad": """
  <path d="M4 128 C4 104 30 92 64 92 C98 92 124 104 124 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M12 86 C12 60 36 44 64 44 C92 44 116 60 116 86 C116 108 94 120 64 120 C34 120 12 108 12 86 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <circle cx="34" cy="40" r="21" fill="{d}" stroke="#05080d" stroke-opacity="0.85" stroke-width="3"/>
  <circle cx="94" cy="40" r="21" fill="{d}" stroke="#05080d" stroke-opacity="0.85" stroke-width="3"/>
  <path d="M16 70 C26 50 44 42 64 42" fill="none" stroke="{l}" stroke-opacity="0.45" stroke-width="3"/>
  <circle cx="34" cy="40" r="11" fill="{e}" fill-opacity="0.32"/>
  <circle cx="94" cy="40" r="11" fill="{e}" fill-opacity="0.32"/>
  <ellipse cx="34" cy="40" rx="7.6" ry="8.4" fill="{l}"/>
  <ellipse cx="94" cy="40" rx="7.6" ry="8.4" fill="{l}"/>
  <ellipse cx="34" cy="40" rx="2.8" ry="6.6" fill="#0a0e14"/>
  <ellipse cx="94" cy="40" rx="2.8" ry="6.6" fill="#0a0e14"/>
  <path d="M50 96 Q64 106 78 96" fill="none" stroke="{l}" stroke-opacity="0.34" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="40" cy="72" rx="7" ry="4.6" fill="{l}" fill-opacity="0.1"/>
  <ellipse cx="88" cy="66" rx="8" ry="5" fill="{l}" fill-opacity="0.1"/>
""",
    "spider": """
  <g stroke="{d}" stroke-width="7" stroke-linecap="round" fill="none">
    <path d="M40 60 L4 34"/><path d="M38 74 L2 68"/><path d="M88 60 L124 34"/><path d="M90 74 L126 68"/>
    <path d="M42 84 L8 112"/><path d="M86 84 L120 112"/>
  </g>
  <path d="M64 34 C96 34 116 60 116 96 C116 116 94 128 64 128 C34 128 12 116 12 96 C12 60 32 34 64 34 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M64 44 L88 66 M64 50 L40 68 M64 58 L88 84" fill="none" stroke="{l}" stroke-opacity="0.14" stroke-width="3"/>
  <path d="M30 46 C40 36 88 36 98 46" fill="none" stroke="{l}" stroke-opacity="0.36" stroke-width="3"/>
  <circle cx="48" cy="58" r="7" fill="{e}" fill-opacity="0.45"/>
  <circle cx="80" cy="58" r="7" fill="{e}" fill-opacity="0.45"/>
  <circle cx="48" cy="58" r="4" fill="{e}"/><circle cx="80" cy="58" r="4" fill="{e}"/>
  <circle cx="46" cy="72" r="2.6" fill="{e}" fill-opacity="0.8"/><circle cx="82" cy="72" r="2.6" fill="{e}" fill-opacity="0.8"/>
  <path d="M56 76 L48 96 M72 76 L80 96" stroke="{l}" stroke-opacity="0.5" stroke-width="5" stroke-linecap="round"/>
""",
    "thug": """
  <path d="M6 128 C6 100 26 86 64 86 C102 86 122 100 122 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.7" stroke-width="2.5"/>
  <path d="M20 118 C30 98 46 90 64 90" fill="none" stroke="{l}" stroke-opacity="0.3" stroke-width="2.6"/>
  <path d="M64 20 C92 20 108 44 108 72 L108 100 C96 90 84 86 64 86 C44 86 32 90 20 100 L20 72 C20 44 36 20 64 20 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M30 78 C40 92 52 98 64 98 C76 98 88 92 98 78" fill="none" stroke="{l}" stroke-opacity="0.22" stroke-width="3"/>
  <path d="M40 44 C50 34 78 34 88 44" fill="none" stroke="{l}" stroke-opacity="0.3" stroke-width="2.6"/>
  <ellipse cx="50" cy="64" rx="6" ry="4" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="78" cy="64" rx="6" ry="4" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="50" cy="64" rx="3.4" ry="3.6" fill="{e}"/>
  <ellipse cx="78" cy="64" rx="3.4" ry="3.6" fill="{e}"/>
  <ellipse cx="50" cy="64" rx="1.4" ry="3.6" fill="#0a0e14"/>
  <ellipse cx="78" cy="64" rx="1.4" ry="3.6" fill="#0a0e14"/>
  <path d="M56 80 Q64 85 72 80" fill="none" stroke="{l}" stroke-opacity="0.25" stroke-width="2.4"/>
  <path d="M100 96 L122 56" stroke="{l}" stroke-opacity="0.55" stroke-width="5" stroke-linecap="round"/>
  <path d="M96 104 L110 84" stroke="#2a1f14" stroke-width="9" stroke-linecap="round"/>
  <path d="M64 20 C92 20 108 44 108 72" fill="none" stroke="{l}" stroke-opacity="0.5" stroke-width="2.6"/>
""",
    "golem": """
  <path d="M2 128 C2 106 22 94 64 94 C106 94 126 106 126 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.7" stroke-width="2.5"/>
  <path d="M12 96 L34 84 L94 84 L116 96 L116 128 L12 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.6" stroke-width="2.5"/>
  <path d="M24 20 L104 20 L118 48 L94 86 L34 86 L10 48 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M24 20 L104 20 L108 32 L20 32 Z" fill="{l}" fill-opacity="0.14"/>
  <path d="M34 52 L58 44 M76 66 L100 56 M44 74 L66 70" stroke="{l}" stroke-opacity="0.22" stroke-width="3" stroke-linecap="round"/>
  <path d="M28 24 L40 42 L32 56" fill="none" stroke="{d}" stroke-width="3" stroke-linecap="round"/>
  <circle cx="46" cy="52" r="10" fill="{e}" fill-opacity="0.28"/>
  <circle cx="84" cy="52" r="10" fill="{e}" fill-opacity="0.28"/>
  <ellipse cx="46" cy="52" rx="6" ry="6.6" fill="{e}"/>
  <ellipse cx="84" cy="52" rx="6" ry="6.6" fill="{e}"/>
  <ellipse cx="46" cy="52" rx="2.4" ry="6" fill="#0a0e14"/>
  <ellipse cx="84" cy="52" rx="2.4" ry="6" fill="#0a0e14"/>
""",
    "warden": """
  <path d="M2 128 C2 102 24 88 64 88 C104 88 126 102 126 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.75" stroke-width="2.5"/>
  <ellipse cx="26" cy="106" rx="22" ry="16" fill="{d}" stroke="#05080d" stroke-opacity="0.85" stroke-width="2.5"/>
  <ellipse cx="102" cy="106" rx="22" ry="16" fill="{d}" stroke="#05080d" stroke-opacity="0.85" stroke-width="2.5"/>
  <path d="M18 100 C24 94 34 94 40 100" fill="none" stroke="{l}" stroke-opacity="0.35" stroke-width="2.6"/>
  <path d="M88 100 C94 94 104 94 110 100" fill="none" stroke="{l}" stroke-opacity="0.35" stroke-width="2.6"/>
  <path d="M34 96 L94 96 L98 128 L30 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.7" stroke-width="2.5"/>
  <path d="M64 100 L80 110 L80 124 L64 130 L48 124 L48 110 Z" fill="none" stroke="{l}" stroke-opacity="0.4" stroke-width="2.4"/>
  <path d="M38 22 L90 22 L100 44 L84 74 L44 74 L28 44 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M38 22 L90 22 L94 32 L34 32 Z" fill="{l}" fill-opacity="0.16"/>
  <path d="M42 50 L86 50" stroke="{e}" stroke-opacity="0.5" stroke-width="9" stroke-linecap="round"/>
  <path d="M42 50 L86 50" stroke="{e}" stroke-width="3.4" stroke-linecap="round"/>
  <path d="M50 26 L78 26" stroke="{l}" stroke-opacity="0.45" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M100 22 L118 4 M28 22 L10 4" stroke="{l}" stroke-opacity="0.4" stroke-width="3" stroke-linecap="round"/>
  <path d="M30 44 L18 60" stroke="{l}" stroke-opacity="0.28" stroke-width="2.6" stroke-linecap="round"/>
  <path d="M98 44 L110 60" stroke="{l}" stroke-opacity="0.28" stroke-width="2.6" stroke-linecap="round"/>
""",
    "hound": """
  <path d="M4 128 C4 104 30 92 64 92 C98 92 124 104 124 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M64 26 C96 26 116 50 116 82 C116 106 96 120 64 120 C32 120 12 106 12 82 C12 50 32 26 64 26 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M24 34 L18 2 L48 20 Z" fill="{d}"/>
  <path d="M104 34 L110 2 L80 20 Z" fill="{d}"/>
  <path d="M18 70 C28 44 44 30 64 28" fill="none" stroke="{l}" stroke-opacity="0.42" stroke-width="3"/>
  <circle cx="46" cy="68" r="9" fill="{e}" fill-opacity="0.35"/>
  <circle cx="84" cy="68" r="9" fill="{e}" fill-opacity="0.35"/>
  <circle cx="46" cy="68" r="5" fill="{e}"/><circle cx="84" cy="68" r="5" fill="{e}"/>
  <circle cx="44" cy="66" r="1.8" fill="#0a0e14"/><circle cx="82" cy="66" r="1.8" fill="#0a0e14"/>
  <path d="M40 96 L64 88 L88 96" fill="none" stroke="{l}" stroke-opacity="0.22" stroke-width="3"/>
  <path d="M44 96 L50 112 L56 96 L64 114 L72 96 L78 112 L84 96" fill="{l}" fill-opacity="0.5"/>
""",
    "shaman": """
  <path d="M4 128 C4 100 30 84 64 84 C98 84 124 100 124 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M64 14 C92 14 108 42 108 72 C108 96 90 110 64 110 C38 110 20 96 20 72 C20 42 36 14 64 14 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M40 20 L20 -6 L50 8 Z" fill="{d}"/>
  <path d="M88 20 L108 -6 L78 8 Z" fill="{d}"/>
  <path d="M42 32 L36 16 L50 24 Z" fill="{d}"/>
  <path d="M86 32 L92 16 L78 24 Z" fill="{d}"/>
  <path d="M20 66 C30 40 46 26 64 22" fill="none" stroke="{l}" stroke-opacity="0.4" stroke-width="3"/>
  <path d="M34 56 L54 56" stroke="#05080d" stroke-opacity="0.75" stroke-width="4" stroke-linecap="round"/>
  <path d="M74 56 L94 56" stroke="#05080d" stroke-opacity="0.75" stroke-width="4" stroke-linecap="round"/>
  <ellipse cx="44" cy="68" rx="8" ry="5" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="84" cy="68" rx="8" ry="5" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="44" cy="68" rx="4.6" ry="3.4" fill="{e}"/>
  <ellipse cx="84" cy="68" rx="4.6" ry="3.4" fill="{e}"/>
  <path d="M50 88 L64 96 L78 88" fill="none" stroke="#05080d" stroke-opacity="0.7" stroke-width="3.4" stroke-linecap="round"/>
  <path d="M54 90 L54 100 M64 94 L64 104 M74 90 L74 100" stroke="{l}" stroke-opacity="0.45" stroke-width="2.4" stroke-linecap="round"/>
  <circle cx="14" cy="60" r="4" fill="{e}" fill-opacity="0.65"/><circle cx="114" cy="60" r="4" fill="{e}" fill-opacity="0.65"/>
""",
    "archer": """
  <path d="M6 128 C6 102 28 90 66 90 C104 90 122 102 122 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M66 16 C94 16 110 42 110 74 L110 104 C98 94 84 90 66 90 C48 90 34 94 22 104 L22 74 C22 42 38 16 66 16 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M30 88 C40 96 52 100 66 100 C80 100 92 96 102 88" fill="none" stroke="{l}" stroke-opacity="0.2" stroke-width="3"/>
  <path d="M36 52 C46 40 86 40 96 52" fill="none" stroke="{l}" stroke-opacity="0.34" stroke-width="2.8"/>
  <path d="M40 62 C48 54 84 54 92 62 L88 78 C80 84 52 84 44 78 Z" fill="#0a0e14" fill-opacity="0.85"/>
  <ellipse cx="56" cy="66" rx="4.6" ry="2.6" fill="{e}"/>
  <ellipse cx="76" cy="66" rx="4.6" ry="2.6" fill="{e}"/>
  <path d="M46 80 L86 80" stroke="{l}" stroke-opacity="0.22" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M66 16 C94 16 110 42 110 74" fill="none" stroke="{l}" stroke-opacity="0.5" stroke-width="2.8"/>
  <path d="M118 26 C126 56 126 92 118 120" fill="none" stroke="{l}" stroke-opacity="0.5" stroke-width="3.2"/>
  <path d="M118 26 L118 120" stroke="{l}" stroke-opacity="0.22" stroke-width="1.2"/>
  <path d="M118 70 L124 70" stroke="#e8e2cf" stroke-opacity="0.7" stroke-width="2"/>
  <path d="M14 96 L2 70" stroke="{d}" stroke-width="5" stroke-linecap="round"/>
""",
    "corrupted_bishop": """
  <circle cx="64" cy="52" r="46" fill="none" stroke="{e}" stroke-opacity="0.22" stroke-width="3"/>
  <path d="M8 128 C8 100 32 88 64 88 C96 88 120 100 120 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M64 6 C82 6 92 26 92 52 L92 82 L64 96 L36 82 L36 52 C36 26 46 6 64 6 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M64 6 L64 -6 M52 14 L44 0 M76 14 L84 0" stroke="{l}" stroke-opacity="0.5" stroke-width="3" stroke-linecap="round"/>
  <path d="M36 60 C42 40 54 24 64 18" fill="none" stroke="{l}" stroke-opacity="0.32" stroke-width="3"/>
  <ellipse cx="64" cy="52" rx="16" ry="20" fill="{e}" fill-opacity="0.22"/>
  <ellipse cx="64" cy="52" rx="9" ry="14" fill="{e}"/>
  <ellipse cx="64" cy="52" rx="3.2" ry="9" fill="#0a0e14"/>
  <path d="M40 88 L22 128 M88 88 L106 128" stroke="{d}" stroke-width="5" stroke-opacity="0.85"/>
  <circle cx="24" cy="58" r="4" fill="{e}" fill-opacity="0.65"/><circle cx="104" cy="58" r="4" fill="{e}" fill-opacity="0.65"/>
""",
    "depth_lord": """
  <circle cx="64" cy="58" r="52" fill="none" stroke="{e}" stroke-opacity="0.18" stroke-width="3"/>
  <path d="M2 128 C2 100 28 86 64 86 C100 86 126 100 126 128 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.8" stroke-width="2.5"/>
  <path d="M64 26 C104 26 124 56 120 88 C116 112 94 124 64 124 C34 124 12 112 8 88 C4 56 24 26 64 26 Z" fill="{d}" stroke="#05080d" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M26 30 L14 -2 L44 18 Z" fill="{d}"/>
  <path d="M102 30 L114 -2 L84 18 Z" fill="{d}"/>
  <path d="M64 16 L64 -8 L80 14 L64 22 L48 14 Z" fill="{d}"/>
  <path d="M12 70 C22 42 42 28 64 26" fill="none" stroke="{l}" stroke-opacity="0.36" stroke-width="3"/>
  <ellipse cx="44" cy="64" rx="10" ry="7" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="84" cy="64" rx="10" ry="7" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="64" cy="88" rx="13" ry="8" fill="{e}" fill-opacity="0.4"/>
  <ellipse cx="44" cy="64" rx="3.6" ry="7" fill="{e}"/><ellipse cx="84" cy="64" rx="3.6" ry="7" fill="{e}"/>
  <ellipse cx="64" cy="88" rx="3.6" ry="8" fill="{e}"/>
  <path d="M42 106 Q64 118 86 106" fill="none" stroke="{l}" stroke-opacity="0.28" stroke-width="3.4" stroke-linecap="round"/>
  <path d="M46 106 L48 118 M64 110 L64 124 M82 106 L80 118" stroke="{l}" stroke-opacity="0.4" stroke-width="2.6" stroke-linecap="round"/>
""",
}

RANK = {"warden": "elite", "hound": "elite", "depth_lord": "boss", "corrupted_bishop": "boss"}


def enemy_svg(def_id: str) -> str:
    style = ENEMY_STYLE[def_id]
    rank = RANK.get(def_id, "normal")
    aura = ""
    if rank == "boss":
        aura = (
            f'<circle cx="64" cy="60" r="52" fill="none" stroke="{style["eye"]}" stroke-opacity="0.26" stroke-width="3.5"/>'
            f'<circle cx="64" cy="60" r="44" fill="none" stroke="{style["eye"]}" stroke-opacity="0.13" stroke-width="7"/>'
        )
    elif rank == "elite":
        aura = f'<circle cx="64" cy="60" r="49" fill="none" stroke="#f0b429" stroke-opacity="0.24" stroke-width="3.5"/>'
    shadow_rx = 46 if rank == "boss" else 38
    parts = PARTS[def_id].format(b=style["body"], d=style["dark"], l=style["light"], e=style["eye"])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="b" x1="0" y1="0" x2="0.15" y2="1">
      <stop offset="0" stop-color="{style['body']}"/>
      <stop offset="1" stop-color="{style['dark']}"/>
    </linearGradient>
  </defs>
  {aura}
  <ellipse cx="64" cy="113" rx="{shadow_rx}" ry="7.5" fill="#000000" fill-opacity="0.5"/>
  {parts}
</svg>
'''


def panel_svg(name: str, width: int, height: int, radius: int, tint: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <linearGradient id="p" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{tint}" stop-opacity="0.98"/>
      <stop offset="1" stop-color="#12161f" stop-opacity="0.98"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="{radius}" fill="url(#p)" stroke="#3f4a63" stroke-width="2"/>
  <rect x="3" y="3" width="{width - 6}" height="{max(8, height // 4)}" rx="{radius - 2}" fill="#ffffff" fill-opacity="0.06"/>
</svg>
'''


GLOW_COLOURS = {
    "uncommon": "#5aa9f0",
    "rare": "#f0b429",
    "power": "#9a6ee0",
}


def card_glow(name: str) -> str:
    colour = GLOW_COLOURS[name]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" viewBox="0 0 {CARD_W} {CARD_H}">
  <defs>
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="5"/>
    </filter>
  </defs>
  <rect x="5" y="5" width="{CARD_W - 10}" height="{CARD_H - 10}" rx="14" fill="none"
        stroke="{colour}" stroke-width="7" stroke-opacity="0.55" filter="url(#soft)"/>
  <rect x="4" y="4" width="{CARD_W - 8}" height="{CARD_H - 8}" rx="15" fill="none"
        stroke="{colour}" stroke-width="2.5" stroke-opacity="0.85"/>
</svg>
'''


def panel_frame() -> str:
    return '''<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">
  <defs>
    <linearGradient id="p" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#232b3d"/>
      <stop offset="1" stop-color="#161b27"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="94" height="94" rx="12" fill="url(#p)" stroke="#3f4a63" stroke-width="2"/>
  <rect x="3" y="3" width="90" height="22" rx="10" fill="#ffffff" fill-opacity="0.055"/>
  <rect x="6" y="88" width="84" height="3" rx="1.5" fill="#000000" fill-opacity="0.35"/>
</svg>
'''


def button_svg(state: str) -> str:
    styles = {
        "normal": ("#2a3346", "#6b7a99", "0.06"),
        "hover": ("#4a3c18", "#f0b429", "0.12"),
        "disabled": ("#1b2130", "#333c4f", "0.02"),
    }
    fill, stroke, opacity = styles[state]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">
  <rect x="2" y="2" width="92" height="92" rx="18" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>
  <rect x="5" y="5" width="86" height="30" rx="15" fill="#ffffff" fill-opacity="{opacity}"/>
  <rect x="8" y="86" width="80" height="3" rx="1.5" fill="#000000" fill-opacity="0.32"/>
</svg>
'''


def vignette() -> str:
    """Full-stage darkening layer: keeps the eye on the arena and hides asset edges."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="760" viewBox="0 0 1280 760">
  <defs>
    <radialGradient id="v" cx="0.5" cy="0.42" r="0.80">
      <stop offset="0.42" stop-color="#0a0705" stop-opacity="0"/>
      <stop offset="0.76" stop-color="#04060b" stop-opacity="0.40"/>
      <stop offset="1" stop-color="#070504" stop-opacity="0.88"/>
    </radialGradient>
    <linearGradient id="top" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#020308" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#020308" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="bot" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#020308" stop-opacity="0"/>
      <stop offset="1" stop-color="#020308" stop-opacity="0.62"/>
    </linearGradient>
  </defs>
  <rect width="1280" height="760" fill="url(#v)"/>
  <rect width="1280" height="220" fill="url(#top)"/>
  <rect y="560" width="1280" height="200" fill="url(#bot)"/>
</svg>
"""


def dust() -> str:
    """Tileable ember/dust field, drifted by CSS so the stage never feels frozen."""
    dots = []
    for value in _noise("dust", 96):
        x = 6.0 + value * 500.0
        y = 6.0 + ((value * 5471.0) % 1.0) * 500.0
        radius = 0.6 + ((value * 193.0) % 1.0) * 1.7
        opacity = 0.08 + ((value * 733.0) % 1.0) * 0.32
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}" fill="#ffe6b0" fill-opacity="{opacity:.2f}"/>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  {"".join(dots)}
</svg>
"""


def rune_ring() -> str:
    """Ground ritual circle: ticks and diamonds, no text, so resvg needs no fonts."""
    parts = []
    for index in range(48):
        angle = index * (2 * math.pi / 48)
        major = index % 4 == 0
        inner = 322.0 if major else 336.0
        x0 = 450 + math.cos(angle) * inner
        y0 = 450 + math.sin(angle) * inner
        x1 = 450 + math.cos(angle) * 352.0
        y1 = 450 + math.sin(angle) * 352.0
        width = 3.0 if major else 1.6
        opacity = 0.30 if major else 0.15
        parts.append(
            f'<path d="M{x0:.1f} {y0:.1f} L{x1:.1f} {y1:.1f}" stroke="#f0b429" stroke-opacity="{opacity}" '
            f'stroke-width="{width}" stroke-linecap="round"/>'
        )
    for index in range(12):
        angle = index * (2 * math.pi / 12) + 0.13
        cx = 450 + math.cos(angle) * 398
        cy = 450 + math.sin(angle) * 398
        parts.append(
            f'<path d="M{cx:.1f} {cy - 9:.1f} L{cx + 9:.1f} {cy:.1f} L{cx:.1f} {cy + 9:.1f} L{cx - 9:.1f} {cy:.1f} Z" '
            f'fill="#f0b429" fill-opacity="0.22"/>'
        )
    body = "".join(parts)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="900" viewBox="0 0 900 900">
  <circle cx="450" cy="450" r="380" fill="none" stroke="#f0b429" stroke-opacity="0.10" stroke-width="2"/>
  <circle cx="450" cy="450" r="352" fill="none" stroke="#f0b429" stroke-opacity="0.08" stroke-width="1"/>
  <circle cx="450" cy="450" r="322" fill="none" stroke="#f0b429" stroke-opacity="0.13" stroke-width="1.5"/>
  {body}
</svg>
"""


def energy_orb() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">
  <defs>
    <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0.55" stop-color="#38bdf8" stop-opacity="0.32"/>
      <stop offset="1" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="core" cx="0.38" cy="0.32" r="0.80">
      <stop offset="0" stop-color="#f2fcff" stop-opacity="0.98"/>
      <stop offset="0.32" stop-color="#38bdf8" stop-opacity="0.96"/>
      <stop offset="1" stop-color="#0b3b57" stop-opacity="0.96"/>
    </radialGradient>
  </defs>
  <circle cx="80" cy="80" r="74" fill="url(#halo)"/>
  <circle cx="80" cy="80" r="58" fill="url(#core)"/>
  <circle cx="80" cy="80" r="58" fill="none" stroke="#d6f2ff" stroke-opacity="0.45" stroke-width="2"/>
  <circle cx="80" cy="80" r="64" fill="none" stroke="#7dd3fc" stroke-opacity="0.22" stroke-width="1.5"/>
  <ellipse cx="61" cy="53" rx="19" ry="12" fill="#ffffff" fill-opacity="0.40" transform="rotate(-24 61 53)"/>
</svg>
"""


def title_lockup() -> str:
    """Ornamental rule flanking the CSS-rendered title. No text inside the art."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="560" height="120" viewBox="0 0 560 120">
  <defs>
    <linearGradient id="rule" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#f0b429" stop-opacity="0"/>
      <stop offset="0.55" stop-color="#f0b429" stop-opacity="0.7"/>
      <stop offset="1" stop-color="#f0b429" stop-opacity="0.95"/>
    </linearGradient>
  </defs>
  <path d="M28 60 H236" stroke="url(#rule)" stroke-width="2" stroke-linecap="round"/>
  <path d="M532 60 H324" stroke="url(#rule)" stroke-width="2" stroke-linecap="round"/>
  <path d="M280 42 L298 60 L280 78 L262 60 Z" fill="#f0b429" fill-opacity="0.95"/>
  <path d="M280 50 L289 60 L280 70 L271 60 Z" fill="#fff8e2" fill-opacity="0.9"/>
  <path d="M246 60 H236 M314 60 H324" stroke="#f0b429" stroke-opacity="0.9" stroke-width="3" stroke-linecap="round"/>
  <path d="M28 52 L18 60 L28 68" fill="none" stroke="#f0b429" stroke-opacity="0.8" stroke-width="2" stroke-linecap="round"/>
  <path d="M532 52 L542 60 L532 68" fill="none" stroke="#f0b429" stroke-opacity="0.8" stroke-width="2" stroke-linecap="round"/>
  <circle cx="152" cy="60" r="2.6" fill="#f0b429" fill-opacity="0.7"/>
  <circle cx="408" cy="60" r="2.6" fill="#f0b429" fill-opacity="0.7"/>
</svg>
"""


def player_hero() -> str:
    """The challenger, framed as a bust so it matches the enemy portraits.

    Refined pass: fabric folds and a lantern-side rim light on the hood, two-layer
    glowing eyes, a structured sword (blade / fuller / crossguard / pommel) and a
    lantern with a real frame, flame and halo, plus a ground shadow so the bust reads
    as grounded instead of floating.
    """
    return """<svg xmlns="http://www.w3.org/2000/svg" width="96" height="132" viewBox="0 0 96 132">
  <defs>
    <linearGradient id="cape" x1="0.15" y1="0" x2="0.5" y2="1">
      <stop offset="0" stop-color="#4a4034"/>
      <stop offset="0.55" stop-color="#241d15"/>
      <stop offset="1" stop-color="#0d0a07"/>
    </linearGradient>
    <linearGradient id="hoodG" x1="0.3" y1="0" x2="0.6" y2="1">
      <stop offset="0" stop-color="#63543f"/>
      <stop offset="0.5" stop-color="#33291d"/>
      <stop offset="1" stop-color="#1a1410"/>
    </linearGradient>
    <linearGradient id="blade" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#8f7c5c"/>
      <stop offset="0.5" stop-color="#d9c9a3"/>
      <stop offset="1" stop-color="#fff7e6"/>
    </linearGradient>
    <radialGradient id="faceGlow" cx="0.5" cy="0.45" r="0.6">
      <stop offset="0" stop-color="#9a753c" stop-opacity="0.65"/>
      <stop offset="1" stop-color="#0a0805" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="lamp" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#ffe9b0" stop-opacity="0.95"/>
      <stop offset="0.45" stop-color="#f0b429" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#f0b429" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <ellipse cx="48" cy="127" rx="42" ry="6" fill="#000000" fill-opacity="0.45"/>

  <circle cx="81.5" cy="92" r="20" fill="url(#lamp)"/>

  <path d="M2 132 C2 102 24 88 48 88 C72 88 94 102 94 132 Z" fill="url(#cape)" stroke="#0a0705" stroke-opacity="0.85" stroke-width="3"/>
  <path d="M12 120 C20 104 34 94 48 91" fill="none" stroke="#e8d9bd" stroke-opacity="0.2" stroke-width="2.2"/>
  <path d="M22 126 C30 112 42 100 52 95" fill="none" stroke="#0a0705" stroke-opacity="0.4" stroke-width="2"/>
  <path d="M84 120 C76 106 66 98 54 94" fill="none" stroke="#0a0705" stroke-opacity="0.34" stroke-width="2"/>

  <path d="M48 12 C72 12 86 36 86 64 L86 94 C74 88 62 85 48 85 C34 85 22 88 12 94 L12 64 C12 36 24 12 48 12 Z" fill="url(#hoodG)" stroke="#0a0705" stroke-opacity="0.9" stroke-width="3"/>
  <path d="M20 62 C28 42 38 24 48 18" fill="none" stroke="#0a0705" stroke-opacity="0.35" stroke-width="2.2"/>
  <path d="M32 70 C38 54 44 36 48 28" fill="none" stroke="#e8d9bd" stroke-opacity="0.16" stroke-width="2"/>
  <path d="M84 58 C84 38 70 16 50 13" fill="none" stroke="#ffd98a" stroke-opacity="0.38" stroke-width="2.4" stroke-linecap="round"/>

  <ellipse cx="48" cy="56" rx="18" ry="20" fill="#0a0805"/>
  <ellipse cx="48" cy="58" rx="16" ry="17" fill="url(#faceGlow)"/>
  <path d="M34 50 C36 46 40 44 44 43" fill="none" stroke="#c9a96b" stroke-opacity="0.14" stroke-width="2"/>
  <path d="M62 50 C60 46 56 44 52 43" fill="none" stroke="#c9a96b" stroke-opacity="0.14" stroke-width="2"/>
  <ellipse cx="41" cy="55" rx="4.8" ry="3.4" fill="#ffe6a8" fill-opacity="0.32"/>
  <ellipse cx="55" cy="55" rx="4.8" ry="3.4" fill="#ffe6a8" fill-opacity="0.32"/>
  <ellipse cx="41" cy="55" rx="3.4" ry="2.2" fill="#ffe6a8"/>
  <ellipse cx="55" cy="55" rx="3.4" ry="2.2" fill="#ffe6a8"/>
  <circle cx="41" cy="54.6" r="1.1" fill="#fffdf4"/>
  <circle cx="55" cy="54.6" r="1.1" fill="#fffdf4"/>
  <path d="M37 47 L45 47 M51 47 L59 47" stroke="#000000" stroke-opacity="0.72" stroke-width="2.6" stroke-linecap="round"/>
  <ellipse cx="48" cy="66" rx="9" ry="7" fill="#000000" fill-opacity="0.3"/>
  <path d="M40 72 Q48 75 56 72" fill="none" stroke="#000000" stroke-opacity="0.8" stroke-width="2.4"/>

  <path d="M7 47 L17 87 L8 87 Z" fill="url(#blade)" stroke="#0a0705" stroke-width="1.2"/>
  <path d="M10 55 L14 84" stroke="#6b5a3c" stroke-opacity="0.55" stroke-width="1.3"/>
  <path d="M7 47 L8 87" stroke="#fff7e6" stroke-opacity="0.85" stroke-width="1.3"/>
  <rect x="2" y="86" width="22" height="3.6" rx="1.8" fill="#c9a227" stroke="#6b4f0a" stroke-width="0.9"/>
  <path d="M11 90 L11 99" stroke="#2f2416" stroke-width="3.2" stroke-linecap="round"/>
  <circle cx="11" cy="100" r="2.4" fill="#c9a227" stroke="#6b4f0a" stroke-width="0.8"/>

  <path d="M81.5 74 V79" stroke="#c9a227" stroke-width="1.8"/>
  <circle cx="81.5" cy="79" r="2.4" fill="none" stroke="#c9a227" stroke-width="1.6"/>
  <rect x="74" y="82" width="15" height="19" rx="3.2" fill="#241a0e" stroke="#c9a227" stroke-width="1.5"/>
  <path d="M79 84 V101 M84 84 V101" stroke="#c9a227" stroke-width="1.1" stroke-opacity="0.75"/>
  <rect x="76" y="84" width="11" height="15" rx="2" fill="#ffd98a" fill-opacity="0.22"/>
  <path d="M81.5 94 C79.6 91 79.6 88.6 81.5 85.5 C83.4 88.6 83.4 91 81.5 94 Z" fill="#fff2c8"/>
  <path d="M81.5 92 C80.7 90.4 80.7 89 81.5 87.6 C82.3 89 82.3 90.4 81.5 92 Z" fill="#ffffff"/>
</svg>
"""

def arena_floor() -> str:
    """Perspective dais so the creatures stand on something instead of floating."""
    stones = []
    for value in _noise("floor", 26):
        x = 40 + value * 920
        y = 180 + ((value * 5077.0) % 1.0) * 110
        width = 26 + ((value * 311.0) % 1.0) * 64
        skew = 4 + ((value * 733.0) % 1.0) * 8
        opacity = 0.03 + ((value * 97.0) % 1.0) * 0.05
        stones.append(
            f'<path d="M{x:.1f} {y:.1f} L{x + width:.1f} {y - skew:.1f} L{x + width:.1f} {y + 8:.1f} '
            f'L{x:.1f} {y + 8 + skew:.1f} Z" fill="#c9b090" fill-opacity="{opacity:.3f}"/>'
        )
    body = "".join(stones)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="300" viewBox="0 0 1000 300">
  <defs>
    <linearGradient id="floorG" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2a2118" stop-opacity="0.12"/>
      <stop offset="0.55" stop-color="#1d1710" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#0c0906" stop-opacity="0.92"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.5" cy="1" r="0.75">
      <stop offset="0" stop-color="#f0b429" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#f0b429" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="maskGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="1"/>
    </linearGradient>
    <mask id="fade">
      <rect width="1000" height="300" fill="url(#maskGrad)"/>
    </mask>
  </defs>
  <g mask="url(#fade)">
    <rect width="1000" height="300" fill="url(#floorG)"/>
    <ellipse cx="500" cy="300" rx="480" ry="185" fill="url(#glow)"/>
    <ellipse cx="500" cy="300" rx="336" ry="122" fill="none" stroke="#c2a880" stroke-opacity="0.12" stroke-width="1.5"/>
    <ellipse cx="500" cy="300" rx="246" ry="88" fill="none" stroke="#c2a880" stroke-opacity="0.09" stroke-width="1.2"/>
    <ellipse cx="500" cy="300" rx="156" ry="56" fill="none" stroke="#f0b429" stroke-opacity="0.16" stroke-width="1.4"/>
    {body}
  </g>
</svg>
"""

CARD_ART_W, CARD_ART_H = 200, 114

# Illustrations that sit inside the description well of a WEB card only. The shared card_body
# PNGs keep their zone geometry untouched, so the pygame view is unaffected.
CARD_ART = {
    "attack": """
  <rect width="200" height="114" fill="#150a09"/>
  <ellipse cx="100" cy="60" rx="110" ry="70" fill="url(#hit)"/>
  <path d="M18 104 L166 10" stroke="#f6ded2" stroke-opacity="0.16" stroke-width="17" stroke-linecap="round"/>
  <path d="M18 104 L166 10" stroke="#fff3ea" stroke-opacity="0.55" stroke-width="3.6" stroke-linecap="round"/>
  <path d="M40 18 L150 96" stroke="#ff9f7f" stroke-opacity="0.22" stroke-width="9" stroke-linecap="round"/>
  <path d="M30 74 L96 34 M42 90 L112 48 M56 104 L126 62" stroke="#ffd0b8" stroke-opacity="0.28" stroke-width="1.6" stroke-linecap="round"/>
  <path d="M118 40 L128 50 M126 34 L136 44 M110 48 L120 58" stroke="#ffe9d6" stroke-opacity="0.5" stroke-width="1.4" stroke-linecap="round"/>
  <circle cx="132" cy="30" r="2.2" fill="#fff3ea" fill-opacity="0.9"/>
  <circle cx="150" cy="52" r="1.6" fill="#ffd0b8" fill-opacity="0.8"/>
  <circle cx="108" cy="22" r="1.4" fill="#ffd0b8" fill-opacity="0.7"/>
  <circle cx="64" cy="86" r="1.8" fill="#fff3ea" fill-opacity="0.6"/>
""",
    "skill": """
  <rect width="200" height="114" fill="#0a0f16"/>
  <ellipse cx="100" cy="58" rx="95" ry="62" fill="url(#ward)"/>
  <circle cx="100" cy="57" r="40" fill="none" stroke="#9fd0ff" stroke-opacity="0.35" stroke-width="1.6"/>
  <circle cx="100" cy="57" r="30" fill="none" stroke="#cfe8ff" stroke-opacity="0.22" stroke-width="1.2"/>
  <path d="M100 20 L130 34 L130 62 C130 82 116 94 100 100 C84 94 70 82 70 62 L70 34 Z" fill="none" stroke="#dcefff" stroke-opacity="0.6" stroke-width="2.2"/>
  <path d="M100 34 L100 86 M84 60 L116 60" stroke="#cfe8ff" stroke-opacity="0.3" stroke-width="1.4"/>
  <path d="M100 52 L112 62 L100 72 L88 62 Z" fill="#bfe0ff" fill-opacity="0.5"/>
  <path d="M26 57 H58 M142 57 H174" stroke="#9fd0ff" stroke-opacity="0.3" stroke-width="1.6" stroke-linecap="round"/>
  <circle cx="100" cy="57" r="3.4" fill="#eaf6ff" fill-opacity="0.9"/>
  <circle cx="52" cy="26" r="1.6" fill="#cfe8ff" fill-opacity="0.7"/>
  <circle cx="150" cy="86" r="1.8" fill="#cfe8ff" fill-opacity="0.6"/>
""",
    "power": """
  <rect width="200" height="114" fill="#0e0913"/>
  <ellipse cx="100" cy="58" rx="98" ry="64" fill="url(#aura)"/>
  <path d="M100 16 L136 58 L100 100 L64 58 Z" fill="none" stroke="#d3b0ff" stroke-opacity="0.5" stroke-width="2"/>
  <path d="M100 28 L124 58 L100 88 L76 58 Z" fill="#b98cff" fill-opacity="0.22"/>
  <circle cx="100" cy="58" r="15" fill="url(#core)"/>
  <circle cx="100" cy="58" r="24" fill="none" stroke="#e6d2ff" stroke-opacity="0.3" stroke-width="1.4"/>
  <path d="M100 24 V34 M100 82 V92 M66 58 H78 M122 58 H134" stroke="#e6d2ff" stroke-opacity="0.45" stroke-width="1.6" stroke-linecap="round"/>
  <path d="M44 30 L54 40 M156 30 L146 40 M44 86 L54 76 M156 86 L146 76" stroke="#c9a6ff" stroke-opacity="0.3" stroke-width="1.4" stroke-linecap="round"/>
  <circle cx="58" cy="44" r="1.8" fill="#e6d2ff" fill-opacity="0.8"/>
  <circle cx="144" cy="70" r="2" fill="#e6d2ff" fill-opacity="0.7"/>
  <circle cx="128" cy="34" r="1.4" fill="#e6d2ff" fill-opacity="0.6"/>
""",
}

CARD_ART_DEFS = {
    "hit": ('radialGradient', 'cx="0.5" cy="0.5" r="0.5"', [(0, "#c0392b", 0.55), (1, "#c0392b", 0)]),
    "ward": ('radialGradient', 'cx="0.5" cy="0.5" r="0.5"', [(0, "#2f6fb5", 0.5), (1, "#2f6fb5", 0)]),
    "aura": ('radialGradient', 'cx="0.5" cy="0.5" r="0.5"', [(0, "#7b4bb5", 0.55), (1, "#7b4bb5", 0)]),
    "core": ('radialGradient', 'cx="0.45" cy="0.4" r="0.6"', [(0, "#ffffff", 0.95), (0.5, "#b98cff", 0.9), (1, "#4a2b7a", 0.95)]),
}


def card_art(kind: str) -> str:
    defs = []
    for name, (tag, attrs, stops) in CARD_ART_DEFS.items():
        body = "".join(
            f'<stop offset="{offset}" stop-color="{colour}" stop-opacity="{opacity}"/>'
            for offset, colour, opacity in stops
        )
        defs.append(f'<{tag} id="{name}" {attrs}>{body}</{tag}>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_ART_W}" height="{CARD_ART_H}" '
        f'viewBox="0 0 {CARD_ART_W} {CARD_ART_H}">'
        f'<defs>{"".join(defs)}</defs>{CARD_ART[kind]}'
        f'<rect width="{CARD_ART_W}" height="{CARD_ART_H}" fill="none" stroke="#000000" stroke-opacity="0.35" stroke-width="2"/>'
        '</svg>'
    )

def main() -> int:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    written = []

    for kind in KINDS:
        path = SVG_DIR / f"card_body_{kind}.svg"
        path.write_text(card_body(kind), encoding="utf-8")
        written.append(path.name)
    for rarity in RARITY:
        path = SVG_DIR / f"card_frame_{rarity}.svg"
        path.write_text(card_frame(rarity), encoding="utf-8")
        written.append(path.name)

    (SVG_DIR / "icon_cost_gem.svg").write_text(cost_gem(), encoding="utf-8")
    written.append("icon_cost_gem.svg")

    for name in ICONS:
        path = SVG_DIR / f"icon_{name}.svg"
        path.write_text(icon_svg(name), encoding="utf-8")
        written.append(path.name)

    for def_id in ENEMY_STYLE:
        path = SVG_DIR / f"enemy_{def_id}.svg"
        path.write_text(enemy_svg(def_id), encoding="utf-8")
        written.append(path.name)

    (SVG_DIR / "panel_log.svg").write_text(panel_svg("panel_log", 304, 380, 16, "#1b2030"), encoding="utf-8")
    written.append("panel_log.svg")

    for name in GLOW_COLOURS:
        (SVG_DIR / f"card_glow_{name}.svg").write_text(card_glow(name), encoding="utf-8")
        written.append(f"card_glow_{name}.svg")

    (SVG_DIR / "panel_frame.svg").write_text(panel_frame(), encoding="utf-8")
    written.append("panel_frame.svg")
    for state in ("normal", "hover", "disabled"):
        (SVG_DIR / f"btn_{state}.svg").write_text(button_svg(state), encoding="utf-8")
        written.append(f"btn_{state}.svg")

    for name, builder in (
        ("vignette", vignette),
        ("dust", dust),
        ("rune_ring", rune_ring),
        ("energy_orb", energy_orb),
        ("title_lockup", title_lockup),
        ("player_hero", player_hero),
        ("arena_floor", arena_floor),
        ("card_art_attack", lambda: card_art("attack")),
        ("card_art_skill", lambda: card_art("skill")),
        ("card_art_power", lambda: card_art("power")),
    ):
        (SVG_DIR / f"{name}.svg").write_text(builder(), encoding="utf-8")
        written.append(f"{name}.svg")

    probe = SVG_DIR / "probe.svg"
    if probe.exists():
        probe.unlink()

    print(f"wrote {len(written)} svg sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
