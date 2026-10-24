"""Screen drawing. Pure: takes a view model, returns the clickable areas."""

import math

import pygame

from . import theme
from .draw import bar, chip, glow, intent_icon, panel, shadow, text, text_width, vertical_gradient, wrap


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


def background(surface):
    surface.blit(vertical_gradient((theme.WIDTH, theme.HEIGHT), theme.BG_TOP, theme.BG_BOTTOM), (0, 0))
    layer = pygame.Surface((theme.WIDTH, theme.HEIGHT), pygame.SRCALPHA)
    for radius, colour in ((560, (96, 62, 168, 22)), (380, (44, 96, 158, 18)), (250, (150, 96, 44, 12))):
        pygame.draw.circle(layer, colour, (theme.WIDTH // 2, theme.HEIGHT + 80), radius)
    pygame.draw.circle(layer, (78, 100, 150, 16), (theme.FIELD_W // 2, 300), 330)
    for x in range(0, theme.WIDTH, 56):
        pygame.draw.line(layer, (150, 180, 230, 8), (x, 100), (x, theme.HEIGHT))
    for y in range(100, theme.HEIGHT, 56):
        pygame.draw.line(layer, (150, 180, 230, 8), (0, y), (theme.WIDTH, y))
    surface.blit(layer, (0, 0))


def header(surface, view_model):
    rect = pygame.Rect(24, 16, theme.WIDTH - 48, 82)
    shadow(surface, rect, radius=16, spread=6, alpha=70)
    panel(surface, rect, theme.PANEL, theme.PANEL_EDGE, radius=16)
    text(surface, view_model.title, (rect.x + 22, rect.y + 12), theme.FONT_TITLE, theme.TEXT, bold=True)
    subtitle = view_model.subtitle
    extras = [value for value in (view_model.statuses, f"牌组 {view_model.deck_size}") if value]
    if extras:
        subtitle += "   ·   " + "   ·   ".join(extras)
    text(surface, subtitle, (rect.x + 22, rect.y + 50), theme.FONT_SMALL, theme.MUTED)

    hp_rect = pygame.Rect(rect.right - 470, rect.y + 22, 230, 16)
    bar(surface, hp_rect, view_model.hp / max(1, view_model.max_hp), theme.HP)
    text(surface, f"生命 {view_model.hp}/{view_model.max_hp}", (hp_rect.x, hp_rect.y + 22), theme.FONT_SMALL, theme.MUTED)

    text(surface, f"金币 {view_model.gold}", (rect.right - 190, rect.y + 18), theme.FONT_H2, theme.GOLD, bold=True)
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
    panel(surface, rect, theme.PANEL, theme.PANEL_EDGE, radius=12)
    text(surface, "牌堆", (rect.x + 14, rect.y + 10), theme.FONT_SMALL, theme.MUTED)
    rows = (("抽牌堆", piles.get("draw", 0), theme.ENERGY),
            ("弃牌堆", piles.get("discard", 0), theme.MUTED),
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
        panel(
            surface, rect,
            (44, 34, 58) if potion else theme.PANEL,
            theme.ACCENT if hovered else theme.PANEL_EDGE,
            radius=12, width=2 if hovered else 1,
        )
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
    glow(surface, rect, theme.ACCENT if hovered else (110, 130, 190), radius=14, strength=3 if hovered else 2)
    panel(surface, rect, (62, 50, 24) if hovered else (34, 40, 58), theme.ACCENT if hovered else theme.PANEL_EDGE, radius=14)
    text(surface, "结束回合  [E]", rect.center, theme.FONT_H2, theme.ACCENT if hovered else theme.TEXT, bold=True, anchor="center")
    layout.button(rect, ("end_turn", None))


def enemy_card(surface, enemy, rect, selected, flash, layout, shake=0.0, drop=False):
    if shake:
        rect = rect.move(int(math.sin(pygame.time.get_ticks() / 24) * 7 * shake), 0)
    if drop:
        glow(surface, rect, theme.GOOD, radius=16, strength=4)
    hovered = rect.collidepoint(pointer())
    shadow(surface, rect, radius=16, spread=6, alpha=80 if hovered or selected else 60)
    panel(surface, rect, theme.PANEL_LIGHT, theme.ACCENT if selected else theme.PANEL_EDGE, radius=16, width=2 if selected else 1)
    if flash:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        layer.fill((255, 96, 96, 70))
        surface.blit(layer, rect.topleft)
    if hovered and not selected:
        glow(surface, rect, theme.ACCENT, radius=16, strength=2)

    text(surface, f"{enemy.index}. {enemy.name}", (rect.x + 14, rect.y + 12), theme.FONT_H2, theme.TEXT, bold=True)
    text(surface, f"{enemy.hp}/{enemy.max_hp}", (rect.right - 14, rect.y + 14), theme.FONT_SMALL, theme.MUTED, anchor="topright")
    hp_rect = pygame.Rect(rect.x + 14, rect.y + 42, rect.width - 28, 12)
    bar(surface, hp_rect, enemy.hp / max(1, enemy.max_hp), theme.HP)
    if flash:
        highlight = pygame.Surface(hp_rect.size, pygame.SRCALPHA)
        highlight.fill((255, 240, 240, 110))
        surface.blit(highlight, hp_rect.topleft)

    intent_rect = pygame.Rect(rect.x + 14, rect.y + 62, rect.width - 28, 32)
    panel(surface, intent_rect, (52, 38, 22), (132, 92, 44), radius=10)
    kind = intent_icon(surface, (intent_rect.x + 20, intent_rect.centery), enemy.intent)
    tint = {"attack": theme.BAD, "attack_multi": theme.BAD, "block": theme.BLOCK, "debuff": (216, 140, 232)}.get(kind, theme.ACCENT)
    text(surface, enemy.intent, (intent_rect.x + 38, intent_rect.y + 8), theme.FONT_SMALL, tint, bold=True)

    cursor_x = rect.x + 14
    chip_y = rect.y + 104
    if enemy.block:
        cursor_x += chip(surface, (cursor_x, chip_y), f"格挡 {enemy.block}", theme.BLOCK, (30, 48, 78)) + 8
    if enemy.statuses:
        chip(surface, (cursor_x, chip_y), enemy.statuses, theme.TEXT, (64, 46, 84))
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


def _paint_card(hand_card, size, hovered) -> pygame.Surface:
    """Draw one card onto its own surface so it can be lifted, scaled and cached."""
    key = (hand_card.uid, hand_card.cost, hand_card.name, hand_card.kind, hand_card.desc, hand_card.playable, size, hovered)
    cached = _painted_cache.get(key)
    if cached is not None:
        return cached

    surface = pygame.Surface(size, pygame.SRCALPHA)
    rect = surface.get_rect()
    surface.blit(_card_body(size, hand_card.kind), (0, 0))
    edge = theme.ACCENT if hovered else theme.KIND_EDGE.get(hand_card.kind, theme.PANEL_EDGE)
    pygame.draw.rect(surface, edge, rect, width=2 if hovered else 1, border_radius=14)

    text(surface, str(hand_card.cost), (14, 6), 30, theme.ACCENT, bold=True)
    text(surface, hand_card.name, (46, 12), theme.FONT_H2, theme.TEXT if hand_card.playable else theme.MUTED, bold=True)
    text(surface, hand_card.kind, (14, 40), theme.FONT_SMALL, (222, 228, 240))
    pygame.draw.line(surface, theme.PANEL_EDGE, (12, 62), (rect.width - 12, 62))

    line_y = 74
    for line in wrap(hand_card.desc, theme.FONT_SMALL, rect.width - 26)[:6]:
        text(surface, line, (12, line_y), theme.FONT_SMALL, (238, 242, 250))
        line_y += 17

    if not hand_card.playable:
        text(surface, "能量不足", (rect.centerx, rect.bottom - 42), theme.FONT_SMALL, theme.BAD, anchor="center")
    text(surface, f"[{hand_card.index}]", (rect.centerx, rect.bottom - 20), theme.FONT_SMALL, (206, 214, 230), anchor="center")

    if len(_painted_cache) > 80:
        _painted_cache.clear()
    _painted_cache[key] = surface
    return surface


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
    surface.blit(_card_body(rect.size, kind), rect.topleft)
    edge = theme.ACCENT if hovered else theme.KIND_EDGE.get(kind, theme.PANEL_EDGE)
    pygame.draw.rect(surface, edge, rect, width=2 if hovered else 1, border_radius=14)
    if hovered:
        glow(surface, rect, theme.ACCENT, radius=14, strength=3)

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
