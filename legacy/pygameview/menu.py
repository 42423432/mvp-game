"""Layered title screens and the in-game save picker.

The menu is view-local chrome: it never touches the presenter. The app walks the
layer stack (main -> select -> newgame / load) while `presenter.session_id is None`,
resumes a slot via `presenter.resume()`, and starts a fresh run on "开始".
"""

import pygame

from . import assets, theme
from .draw import draw_nine, glow, panel, shadow, text, top_highlight
from .screens import Layout, background, pointer

TITLE = "Card Depths"
SUBTITLE = "卡牌深渊 · 回合制卡牌 Roguelike"

# (backend key, label, one-line description) - keep the description honest: it
# mirrors the ModeConfig each key resolves to in backend/domain/modes/.
MODES = (
    ("classic", "经典", "标准 5 层，直取 Boss"),
    ("daily", "每日", "今日全服同一种子"),
    ("endless", "无尽", "敌人逐层增强，挑战极限"),
)
MODE_LABELS = {key: label for key, label, _ in MODES}

CENTER_X = theme.WIDTH // 2
SLOT_X = CENTER_X - 280
SLOT_W = 560


def _slot_label(index: int, slot) -> str:
    if not slot:
        return f"槽位 {index + 1} · 空"
    mode = MODE_LABELS.get(slot.get("mode"), slot.get("mode") or "?")
    return (
        f"槽位 {index + 1} · {mode} · 第 {slot.get('floor', '?')} 层"
        f" · HP {slot.get('hp', '?')}/{slot.get('max_hp', '?')}"
        f" · 金币 {slot.get('gold', '?')}"
    )


def _draw_slot_row(surface, rect, index: int, slot, hovered: bool) -> None:
    occupied = bool(slot)
    shadow(surface, rect, radius=12, spread=5, alpha=80 if hovered else 40)
    if not draw_nine(surface, rect, assets.load("panel_frame"), 0.07):
        panel(
            surface, rect,
            theme.PANEL_LIGHT if hovered else theme.PANEL,
            theme.ACCENT if (hovered and occupied) else theme.PANEL_EDGE,
            radius=12, width=2 if hovered else 1,
        )
    if hovered and occupied:
        glow(surface, rect, theme.ACCENT, radius=12, strength=2)
    colour = theme.TEXT if occupied else theme.MUTED
    text(surface, _slot_label(index, slot), (rect.x + 18, rect.centery),
         theme.FONT_SMALL, colour, bold=occupied, anchor="midleft")


def _mode_card(surface, rect, label, desc, selected, hovered) -> None:
    shadow(surface, rect, radius=14, spread=6, alpha=100 if (selected or hovered) else 55)
    if not draw_nine(surface, rect, assets.load("panel_frame"), 0.07):
        panel(
            surface, rect,
            (46, 40, 22) if selected else theme.PANEL,
            theme.ACCENT if selected else theme.PANEL_EDGE,
            radius=14, width=2 if selected else 1,
        )
    top_highlight(surface, rect, radius=14, alpha=20, height=22)
    if selected:
        glow(surface, rect, theme.ACCENT, radius=14, strength=3)
    elif hovered:
        glow(surface, rect, theme.ACCENT, radius=14, strength=2)
    text(surface, label, (rect.centerx, rect.y + 30), theme.FONT_H2,
         theme.ACCENT if selected else theme.TEXT, bold=True, anchor="center")
    text(surface, desc, (rect.centerx, rect.y + 62), theme.FONT_SMALL, theme.MUTED, anchor="center")


def _primary_button(surface, rect, label, hovered, layout, action) -> None:
    if not draw_nine(surface, rect, assets.load("btn_hover" if hovered else "btn_normal"), 0.07):
        panel(surface, rect, (62, 50, 24) if hovered else (34, 40, 58),
              theme.ACCENT if hovered else theme.PANEL_EDGE, radius=16)
    glow(surface, rect, theme.ACCENT, radius=16, strength=4 if hovered else 2)
    text(surface, label, rect.center, theme.FONT_H2, theme.ACCENT if hovered else theme.TEXT,
         bold=True, anchor="center")
    layout.button(rect, action)


def _secondary_button(surface, rect, label, hovered, layout, action) -> None:
    panel(surface, rect, theme.PANEL_LIGHT if hovered else theme.PANEL,
          theme.ACCENT if hovered else theme.PANEL_EDGE, radius=10, width=2 if hovered else 1)
    text(surface, label, rect.center, theme.FONT_BODY, theme.TEXT, anchor="center")
    layout.button(rect, action)


def _draw_brand(surface) -> None:
    cx = CENTER_X
    title_font = theme.font(56, True)
    title = title_font.render(TITLE, True, theme.TEXT)
    title_rect = title.get_rect(center=(cx, 148))
    halo = pygame.Surface((title.get_width() + 220, 150), pygame.SRCALPHA)
    base_rect = halo.get_rect()
    for step in range(28):
        shrink = step / 28
        inner = base_rect.inflate(-int(base_rect.width * shrink), -int(base_rect.height * shrink))
        pygame.draw.ellipse(halo, (*theme.GOLD, 2), inner)
    surface.blit(halo, (cx - halo.get_width() // 2, title_rect.centery - halo.get_height() // 2))
    surface.blit(title_font.render(TITLE, True, (10, 12, 20)), (title_rect.x + 3, title_rect.y + 4))
    surface.blit(title, title_rect)

    text(surface, SUBTITLE, (cx, 208), theme.FONT_BODY, theme.MUTED, anchor="center")
    ornament_y = 236
    pygame.draw.line(surface, theme.GOLD, (cx - 180, ornament_y), (cx - 42, ornament_y), 2)
    pygame.draw.line(surface, theme.GOLD, (cx + 42, ornament_y), (cx + 180, ornament_y), 2)
    pygame.draw.polygon(
        surface, theme.GOLD,
        [(cx, ornament_y - 6), (cx + 6, ornament_y), (cx, ornament_y + 6), (cx - 6, ornament_y)],
    )


def _screen_title(surface, label) -> None:
    text(surface, label, (CENTER_X, 104), theme.FONT_TITLE, theme.TEXT, bold=True, anchor="center")
    pygame.draw.line(surface, theme.GOLD, (CENTER_X - 90, 138), (CENTER_X + 90, 138), 2)


def main(surface) -> Layout:
    layout = Layout()
    background(surface)
    _draw_brand(surface)

    start_rect = pygame.Rect(CENTER_X - 180, 470, 360, 60)
    _primary_button(surface, start_rect, "开始游戏", start_rect.collidepoint(pointer()), layout, ("menu", "select"))

    quit_rect = pygame.Rect(CENTER_X - 60, 570, 120, 40)
    _secondary_button(surface, quit_rect, "退出", quit_rect.collidepoint(pointer()), layout, ("quit", None))

    text(surface, "点击开始游戏 · Esc 退出", (CENTER_X, 706), theme.FONT_SMALL, theme.MUTED, anchor="center")
    return layout


def select(surface, save_count: int) -> Layout:
    layout = Layout()
    background(surface)
    _screen_title(surface, "开始游戏")

    newgame_rect = pygame.Rect(CENTER_X - 180, 300, 360, 66)
    _primary_button(surface, newgame_rect, "新游戏", newgame_rect.collidepoint(pointer()), layout, ("menu", "newgame"))

    load_rect = pygame.Rect(CENTER_X - 180, 392, 360, 66)
    _primary_button(surface, load_rect, f"读取存档 ({save_count}/3)", load_rect.collidepoint(pointer()), layout, ("menu", "load"))

    back_rect = pygame.Rect(CENTER_X - 60, 520, 120, 40)
    _secondary_button(surface, back_rect, "返回", back_rect.collidepoint(pointer()), layout, ("menu", "main"))

    text(surface, "选择新游戏或读取已有存档", (CENTER_X, 706), theme.FONT_SMALL, theme.MUTED, anchor="center")
    return layout


def newgame(surface, selected_mode) -> Layout:
    layout = Layout()
    background(surface)
    _screen_title(surface, "新游戏")

    card_w, card_h, gap = 240, 104, 22
    total = 3 * card_w + 2 * gap
    start_x = (theme.WIDTH - total) // 2
    card_y = 220
    for position, (key, label, desc) in enumerate(MODES):
        rect = pygame.Rect(start_x + position * (card_w + gap), card_y, card_w, card_h)
        _mode_card(surface, rect, label, desc, key == selected_mode, rect.collidepoint(pointer()))
        layout.button(rect, ("mode", key))

    start_rect = pygame.Rect(CENTER_X - 180, 500, 360, 56)
    _primary_button(surface, start_rect, "开始", start_rect.collidepoint(pointer()), layout, ("start", None))

    back_rect = pygame.Rect(CENTER_X - 60, 600, 120, 40)
    _secondary_button(surface, back_rect, "返回", back_rect.collidepoint(pointer()), layout, ("menu", "select"))

    text(surface, "1/2/3 选模式 · Enter/空格 开始", (CENTER_X, 706), theme.FONT_SMALL, theme.MUTED, anchor="center")
    return layout


def load(surface, save_slots, resume_error="") -> Layout:
    layout = Layout()
    background(surface)
    _screen_title(surface, "读取存档")
    save_slots = save_slots or [None, None, None]

    slot_h, slot_gap, slot_top = 60, 12, 220
    for index in range(3):
        rect = pygame.Rect(SLOT_X, slot_top + index * (slot_h + slot_gap), SLOT_W, slot_h)
        slot = save_slots[index] if index < len(save_slots) else None
        _draw_slot_row(surface, rect, index, slot, rect.collidepoint(pointer()) and bool(slot))
        if slot:
            layout.button(rect, ("slot", index))

    back_rect = pygame.Rect(CENTER_X - 60, 520, 120, 40)
    _secondary_button(surface, back_rect, "返回", back_rect.collidepoint(pointer()), layout, ("menu", "select"))

    if resume_error:
        text(surface, resume_error, (CENTER_X, 706), theme.FONT_SMALL, theme.BAD, anchor="center")
    else:
        text(surface, "点击槽位读取 · 1/2/3 快速选择", (CENTER_X, 706), theme.FONT_SMALL, theme.MUTED, anchor="center")
    return layout


def save_picker(surface, save_slots) -> Layout:
    """Modal overlay drawn over the running game: pick a slot, then save and return to menu."""
    layout = Layout()
    save_slots = save_slots or [None, None, None]

    dim = pygame.Surface((theme.WIDTH, theme.HEIGHT), pygame.SRCALPHA)
    dim.fill((8, 10, 18, 170))
    surface.blit(dim, (0, 0))

    panel_rect = pygame.Rect(CENTER_X - 300, 196, 600, 372)
    shadow(surface, panel_rect, radius=16, spread=8, alpha=130)
    panel(surface, panel_rect, theme.PANEL, theme.PANEL_EDGE, radius=16, width=2)
    top_highlight(surface, panel_rect, radius=16, alpha=22, height=26)
    text(surface, "保存并退出 · 选择槽位", (panel_rect.centerx, panel_rect.y + 30),
         theme.FONT_H2, theme.ACCENT, bold=True, anchor="center")

    for index in range(3):
        rect = pygame.Rect(panel_rect.x + 40, panel_rect.y + 70 + index * 82, panel_rect.width - 80, 66)
        slot = save_slots[index] if index < len(save_slots) else None
        _draw_slot_row(surface, rect, index, slot, rect.collidepoint(pointer()))
        layout.button(rect, ("save_slot", index))

    cancel_rect = pygame.Rect(panel_rect.centerx - 60, panel_rect.bottom - 52, 120, 36)
    cancel_hovered = cancel_rect.collidepoint(pointer())
    panel(surface, cancel_rect, theme.PANEL_LIGHT if cancel_hovered else theme.PANEL,
          theme.ACCENT if cancel_hovered else theme.PANEL_EDGE, radius=10, width=2 if cancel_hovered else 1)
    text(surface, "取消", cancel_rect.center, theme.FONT_BODY, theme.TEXT, anchor="center")
    layout.button(cancel_rect, ("cancel_save", None))

    return layout
