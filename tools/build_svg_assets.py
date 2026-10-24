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
    "common": {"stroke": "#7d879b", "width": 3, "accent": None},
    "uncommon": {"stroke": "#5aa9f0", "width": 4, "accent": "#a9d4ff"},
    "rare": {"stroke": "#f0b429", "width": 4, "accent": "#ffe6a8"},
}


def card_body(kind: str) -> str:
    palette = KINDS[kind]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" viewBox="0 0 {CARD_W} {CARD_H}">
  <defs>
    <linearGradient id="body" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{palette['top']}"/>
      <stop offset="0.45" stop-color="{palette['mid']}"/>
      <stop offset="1" stop-color="{palette['bottom']}"/>
    </linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.30"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#000000" stop-opacity="0.34"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0.10"/>
    </linearGradient>
    <pattern id="grain" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="1" cy="1" r="0.7" fill="#ffffff" fill-opacity="0.05"/>
      <circle cx="4" cy="4" r="0.6" fill="#000000" fill-opacity="0.06"/>
    </pattern>
  </defs>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="url(#body)"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="url(#grain)"/>
  <rect x="4" y="4" width="{CARD_W - 8}" height="62" rx="12" fill="url(#shade)"/>
  <rect x="4" y="4" width="{CARD_W - 8}" height="70" rx="12" fill="url(#gloss)"/>
  <rect x="8" y="76" width="{CARD_W - 16}" height="150" rx="9" fill="#080b12" fill-opacity="0.46"/>
  <rect x="8" y="76" width="{CARD_W - 16}" height="150" rx="9" fill="none" stroke="#ffffff" stroke-opacity="0.07"/>
  <path d="M12 233 H{CARD_W - 12}" stroke="{palette['edge']}" stroke-opacity="0.55" stroke-width="1.5"/>
  <rect x="6" y="{CARD_H - 22}" width="{CARD_W - 12}" height="14" rx="7" fill="{palette['bar']}" fill-opacity="0.55"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="#000000" stroke-opacity="0.45" stroke-width="3"/>
</svg>
'''


def card_frame(rarity: str) -> str:
    spec = RARITY[rarity]
    accent = ""
    if spec["accent"]:
        accent = (
            f'\n  <rect x="6" y="6" width="{CARD_W - 12}" height="{CARD_H - 12}" rx="12" '
            f'fill="none" stroke="{spec["accent"]}" stroke-opacity="0.75" stroke-width="1.5"/>'
        )
    corners = ""
    if rarity == "rare":
        for cx, cy, sx, sy in ((10, 10, 1, 1), (CARD_W - 10, 10, -1, 1), (10, CARD_H - 10, 1, -1), (CARD_W - 10, CARD_H - 10, -1, -1)):
            corners += (
                f'\n  <path d="M{cx} {cy + 18 * sy} L{cx} {cy} L{cx + 18 * sx} {cy}" fill="none" '
                f'stroke="{spec["accent"]}" stroke-width="2.5" stroke-linecap="round"/>'
            )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" viewBox="0 0 {CARD_W} {CARD_H}">
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="{spec['stroke']}" stroke-width="{spec['width']}"/>
  <rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="#ffffff" stroke-opacity="0.16" stroke-width="1"/>{accent}{corners}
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
    "slime": {"body": "#7ace94", "dark": "#3f8a58", "shape": "blob"},
    "toad": {"body": "#8cc46e", "dark": "#4b7a34", "shape": "blob"},
    "spider": {"body": "#9e76d6", "dark": "#5f3f8a", "shape": "blob"},
    "thug": {"body": "#c6846c", "dark": "#7a4530", "shape": "block"},
    "golem": {"body": "#968e80", "dark": "#585045", "shape": "block"},
    "warden": {"body": "#d89c60", "dark": "#8a5a24", "shape": "block"},
    "shaman": {"body": "#a880ce", "dark": "#63457f", "shape": "diamond"},
    "corrupted_bishop": {"body": "#8c78dc", "dark": "#4d3f8a", "shape": "diamond"},
    "depth_lord": {"body": "#c45c8c", "dark": "#7a2f52", "shape": "diamond"},
    "archer": {"body": "#ccb074", "dark": "#7f6532", "shape": "triangle"},
    "hound": {"body": "#ce7474", "dark": "#7f3f3f", "shape": "double"},
}

RANK = {"warden": "elite", "hound": "elite", "depth_lord": "boss", "corrupted_bishop": "boss"}


def enemy_svg(def_id: str) -> str:
    style = ENEMY_STYLE[def_id]
    body, dark = style["body"], style["dark"]
    shape = style["shape"]
    rank = RANK.get(def_id, "normal")
    glow = ""
    if rank == "boss":
        glow = (
            '<circle cx="64" cy="64" r="52" fill="none" stroke="#ef4444" stroke-opacity="0.35" stroke-width="4"/>'
            '<circle cx="64" cy="64" r="44" fill="none" stroke="#ef4444" stroke-opacity="0.18" stroke-width="8"/>'
        )
    elif rank == "elite":
        glow = '<circle cx="64" cy="64" r="48" fill="none" stroke="#f0b429" stroke-opacity="0.30" stroke-width="4"/>'

    if shape == "blob":
        body_path = "M64 26 C92 26 108 44 108 66 C108 90 88 104 64 104 C40 104 20 90 20 66 C20 44 36 26 64 26 Z"
    elif shape == "block":
        body_path = "M34 30 H94 C98 30 100 33 100 37 V92 C100 96 97 99 93 99 H35 C31 99 28 96 28 92 V37 C28 33 31 30 34 30 Z"
    elif shape == "diamond":
        body_path = "M64 20 L104 66 L64 106 L24 66 Z"
    elif shape == "triangle":
        body_path = "M64 24 L106 100 H22 Z"
    else:  # double
        body_path = "M44 34 C58 34 66 46 66 62 C66 82 56 96 44 96 C32 96 22 82 22 62 C22 46 30 34 44 34 Z M84 34 C98 34 106 46 106 62 C106 82 96 96 84 96 C72 96 62 82 62 62 C62 46 70 34 84 34 Z"

    eyes = ""
    if shape == "double":
        for cx in (44, 84):
            eyes += f'<circle cx="{cx}" cy="58" r="9" fill="#f7fbff"/><circle cx="{cx}" cy="59" r="4" fill="#1a1c22"/>'
    else:
        ey = 58 if shape != "blob" else 62
        for cx in (52, 76):
            eyes += f'<circle cx="{cx}" cy="{ey}" r="10" fill="#f7fbff"/><circle cx="{cx}" cy="{ey + 1}" r="4.5" fill="#1a1c22"/>'
            eyes += f'<circle cx="{cx - 3}" cy="{ey - 3}" r="2" fill="#ffffff" fill-opacity="0.9"/>'

    extra = ""
    if def_id == "spider":
        for index in range(4):
            angle = -0.6 + index * 0.4
            for side in (-1, 1):
                x0 = 64 + side * 20
                extra += f'<path d="M{x0} 70 L{64 + side * (44 + index * 4)} {58 + index * 12}" stroke="{dark}" stroke-width="4" stroke-linecap="round"/>'
    if def_id in ("warden",):
        extra += f'<path d="M44 26 L52 14 L60 22 L68 12 L76 22 L84 14 L84 28 Z" fill="#f0b429" stroke="#7a4f04" stroke-width="2"/>'
    if def_id in ("depth_lord", "corrupted_bishop"):
        extra += f'<path d="M50 96 L44 116 M78 96 L84 116" stroke="{dark}" stroke-width="5" stroke-linecap="round"/>'
    if def_id == "archer":
        extra += f'<path d="M30 74 C22 64 22 52 30 42" fill="none" stroke="{dark}" stroke-width="4"/><path d="M30 42 L34 74" stroke="#e8e2cf" stroke-width="2"/>'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="b" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{body}"/>
      <stop offset="1" stop-color="{dark}"/>
    </linearGradient>
    <radialGradient id="shine" cx="0.32" cy="0.22" r="0.7">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  {glow}
  <ellipse cx="64" cy="112" rx="40" ry="7" fill="#000000" fill-opacity="0.45"/>
  <path d="{body_path}" fill="url(#b)" stroke="#0f1218" stroke-opacity="0.55" stroke-width="3"/>
  <path d="{body_path}" fill="url(#shine)"/>
  {extra}
  {eyes}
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

    probe = SVG_DIR / "probe.svg"
    if probe.exists():
        probe.unlink()

    print(f"wrote {len(written)} svg sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
