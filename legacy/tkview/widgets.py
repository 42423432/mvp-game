"""Panels and cards: pure drawing functions, so the app stays an event loop."""

from . import theme
from .draw import bar, chip, label, panel, round_rect


def draw_header(canvas, view_model, width):
    panel(canvas, 12, 10, width - 12, 74, fill=theme.PANEL)
    label(canvas, 26, 30, view_model.title, font=theme.FONT_TITLE)
    label(canvas, 26, 54, view_model.subtitle, font=theme.FONT_SMALL, fill=theme.MUTED)

    bar(canvas, width - 330, 26, 190, 16, view_model.hp / max(1, view_model.max_hp), theme.HP)
    label(canvas, width - 330, 50, f"生命 {view_model.hp}/{view_model.max_hp}", font=theme.FONT_SMALL, fill=theme.MUTED)
    label(canvas, width - 120, 32, f"金币 {view_model.gold}", font=theme.FONT_BODY, fill=theme.ACCENT)
    if view_model.relics:
        names = "、".join(name for name, _ in view_model.relics)
        label(canvas, width - 120, 54, names[:16], font=theme.FONT_SMALL, fill=theme.MUTED)


def draw_enemy(canvas, enemy, x, y, width=250, selected=False):
    height = 92
    outline = theme.ACCENT if selected else theme.LINE
    panel(canvas, x, y, x + width, y + height, fill=theme.PANEL_ALT)
    round_rect(canvas, x, y, x + width, y + height, radius=12, outline=outline, width=2 if selected else 1, fill="")
    label(canvas, x + 14, y + 18, f"{enemy.index}. {enemy.name}", font=theme.FONT_CARD)
    label(canvas, x + width - 14, y + 18, f"{enemy.hp}/{enemy.max_hp}", font=theme.FONT_SMALL, anchor="e", fill=theme.MUTED)
    bar(canvas, x + 14, y + 32, width - 28, 10, enemy.hp / max(1, enemy.max_hp), theme.HP)
    label(canvas, x + 14, y + 58, f"意图 {enemy.intent}", font=theme.FONT_SMALL, fill=theme.ACCENT)
    cursor = x + 14
    if enemy.block:
        cursor += chip(canvas, cursor, y + 68, f"格挡 {enemy.block}", fill=theme.BLOCK) + 6
    if enemy.statuses:
        chip(canvas, cursor, y + 68, enemy.statuses, fill="#3b3350")
    return (x, y, x + width, y + height)


def draw_card(canvas, card, x, y, hovered=False, selected=False):
    kind_color = theme.KIND_COLORS_HOVER.get(card.kind) if hovered else None
    base = kind_color or theme.KIND_COLORS.get(card.kind, theme.PANEL_ALT)
    outline = theme.ACCENT if selected else (theme.TEXT if hovered else theme.LINE)
    lift = 10 if hovered else 0
    top = y - lift
    round_rect(canvas, x, top, x + theme.CARD_W, top + theme.CARD_H, radius=10, fill=base, outline=outline, width=2 if hovered or selected else 1)
    label(canvas, x + 8, top + 12, str(card.cost), font=theme.FONT_NUM, fill=theme.ACCENT)
    label(canvas, x + 30, top + 12, card.name, font=theme.FONT_CARD, fill=theme.TEXT if card.playable else theme.MUTED)
    label(canvas, x + 8, top + 34, card.kind, font=theme.FONT_SMALL, fill=theme.MUTED)
    canvas.create_line(x + 8, top + 48, x + theme.CARD_W - 8, top + 48, fill=theme.LINE)

    line_y = top + 62
    words = card.desc.replace("，", "\n").split("\n")
    for chunk in words[:5]:
        label(canvas, x + 8, line_y, chunk[:12], font=theme.FONT_SMALL, fill=theme.TEXT)
        line_y += 16
    if not card.playable:
        label(canvas, x + theme.CARD_W / 2, top + 48, "能量不足", font=theme.FONT_SMALL, fill=theme.BAD, anchor="center")
    label(canvas, x + theme.CARD_W / 2, top + theme.CARD_H - 16, f"[{card.index}]", font=theme.FONT_SMALL, fill=theme.MUTED, anchor="center")
    return (x, top, x + theme.CARD_W, top + theme.CARD_H)


def draw_choice(canvas, choice, x, y, width):
    height = 64
    panel(canvas, x, y, x + width, y + height, fill=theme.PANEL_ALT)
    label(canvas, x + 16, y + 24, f"[{choice.index}] {choice.label}", font=theme.FONT_CARD)
    detail = choice.detail[:60]
    label(canvas, x + 16, y + 46, detail, font=theme.FONT_SMALL, fill=theme.MUTED)
    return (x, y, x + width, y + height)


def draw_log(canvas, view_model, x, y, width, height, title="战斗记录"):
    panel(canvas, x, y, x + width, y + height, fill=theme.PANEL)
    label(canvas, x + 12, y + 16, title, font=theme.FONT_SMALL, fill=theme.MUTED)
    line_y = y + 38
    styles = {"good": theme.GOOD, "bad": theme.BAD, "enemy": theme.ACCENT, "info": theme.TEXT}
    for line in view_model.log[-7:]:
        label(canvas, x + 12, line_y, line.text[:26], font=theme.FONT_SMALL, fill=styles.get(line.style, theme.TEXT))
        line_y += 17


def draw_hud(canvas, view_model, width, height):
    hud = view_model.hud or {}
    panel(canvas, 12, height - 34, width - 12, height - 8, fill=theme.PANEL)
    bits = [f"输入 {hud.get('input_mode', '?')}"]
    if hud.get("last_intent"):
        bits.append(f"意图 {hud['last_intent']}")
    if hud.get("needs_confirm"):
        bits.append(f"待确认 {hud['needs_confirm']}（y 确认 / c 取消）")
    if hud.get("message"):
        bits.append(str(hud["message"]))
    label(canvas, 24, height - 21, "  |  ".join(bits)[:120], font=theme.FONT_SMALL, fill=theme.MUTED)
