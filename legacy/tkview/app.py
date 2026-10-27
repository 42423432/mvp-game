"""tkinter application: an event loop plus drawing. All decisions come from the presenter."""

import tkinter as tk

from frontend.input import intents as intentlib
from frontend.input.keyboard import TkKeyBinder

from . import theme, widgets
from .draw import label, panel, round_rect


class TkApp:
    def __init__(self, presenter, root=None, animations: bool = True):
        self.presenter = presenter
        self.root = root or tk.Tk()
        self.root.title("Card Depths - MVP 卡牌 Roguelike")
        self.root.configure(bg=theme.BG)
        self.root.geometry(f"{theme.WIDTH}x{theme.HEIGHT}")
        self.root.minsize(880, 560)
        self.canvas = tk.Canvas(self.root, bg=theme.BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.animations = animations
        self.hits = []
        self.floats = []
        self.hover_card = None
        self.hover_choice = None
        self.last_hp = None
        self.running = True
        self.binder = TkKeyBinder(self.root, self.on_intent, self.presenter.view_model)
        self.binder.bind()
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if self.animations:
            self.root.after(33, self.tick)

    # ---------- events ----------
    def on_intent(self, intent) -> None:
        result = self.presenter.handle_intent(intent)
        if result.get("quit"):
            self.on_close()
            return
        self.render()

    def on_click(self, event) -> None:
        for x1, y1, x2, y2, action in reversed(self.hits):
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                action()
                return

    def on_motion(self, event) -> None:
        hover_card = None
        for card in getattr(self, "_card_rects", []):
            x1, y1, x2, y2, index = card
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                hover_card = index
        if hover_card != self.hover_card:
            self.hover_card = hover_card
            self.render()

    def on_close(self) -> None:
        self.running = False
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ---------- rendering ----------
    def _size(self):
        width = max(theme.WIDTH, self.canvas.winfo_width())
        height = max(theme.HEIGHT, self.canvas.winfo_height())
        return width, height

    def render(self) -> None:
        if not self.running:
            return
        view_model = self.presenter.view_model()
        width, height = self._size()
        self.canvas.delete("all")
        self.hits = []
        self._card_rects = []
        widgets.draw_header(self.canvas, view_model, width)
        if view_model.screen == "combat":
            self._render_combat(view_model, width, height)
        else:
            self._render_choices(view_model, width, height)
        widgets.draw_hud(self.canvas, view_model, width, height)
        self._spawn_damage_float(view_model, width)
        self.last_hp = view_model.hp

    def _render_combat(self, view_model, width, height) -> None:
        bar_y = 84
        panel(self.canvas, 16, bar_y, 150, bar_y + 36, fill=theme.PANEL)
        label(self.canvas, 30, bar_y + 18, f"能量 {view_model.energy_label or '-'}", font=theme.FONT_CARD, fill=theme.ENERGY)
        if view_model.block:
            label(self.canvas, 182, bar_y + 18, f"格挡 {view_model.block}", font=theme.FONT_SMALL, fill=theme.BLOCK)
        hint = view_model.target_prompt or view_model.statuses
        if hint:
            label(self.canvas, 292, bar_y + 18, hint, font=theme.FONT_SMALL, fill=theme.ACCENT if view_model.target_prompt else theme.MUTED)

        end_x1, end_y1 = width - 190, bar_y
        round_rect(self.canvas, end_x1, end_y1, width - 16, end_y1 + 36, radius=10, fill=theme.PANEL_ALT, outline=theme.LINE)
        label(self.canvas, (end_x1 + width - 16) / 2, end_y1 + 18, "结束回合 (E)", font=theme.FONT_CARD, anchor="center")
        self.hits.append((end_x1, end_y1, width - 16, end_y1 + 36, lambda: self.on_intent(intentlib.end_turn())))

        card_top = height - 52 - theme.CARD_H
        enemy_y = 132
        for enemy in view_model.enemies:
            rect = widgets.draw_enemy(
                self.canvas, enemy, 16, enemy_y, width=250, selected=enemy.index == view_model.hud.get("target")
            )
            self.hits.append((*rect, self._enemy_action(enemy)))
            enemy_y += 100

        widgets.draw_log(self.canvas, view_model, width - 320, 132, 304, max(120, card_top - 12 - 132))

        total = len(view_model.hand)
        if total:
            span = total * theme.CARD_W + (total - 1) * theme.CARD_GAP
            start_x = max(16, (width - span) / 2)
            for position, card in enumerate(view_model.hand):
                x = start_x + position * (theme.CARD_W + theme.CARD_GAP)
                hovered = self.hover_card == card.index
                rect = widgets.draw_card(self.canvas, card, x, card_top, hovered=hovered, selected=False)
                self._card_rects.append((rect[0], rect[1], rect[2], rect[3], card.index))
                self.hits.append((*rect, self._card_action(card)))

    def _render_choices(self, view_model, width, height) -> None:
        y = 96
        story = getattr(view_model, "story", None)
        if story:
            panel(self.canvas, 32, 96, min(720, width - 360), 176, fill=theme.PANEL)
            label(self.canvas, 48, 112, story.get("name", ""), font=theme.FONT_TITLE, fill=theme.ACCENT)
            line_y = 150
            story_text = str(story.get("text", ""))
            for start in range(0, min(len(story_text), 102), 34):
                label(self.canvas, 48, line_y, story_text[start:start + 34], font=theme.FONT_BODY, fill=theme.TEXT)
                line_y += 22
            y = 200
        for choice in view_model.choices:
            rect = widgets.draw_choice(self.canvas, choice, 32, y, min(560, width - 380))
            self.hits.append((*rect, self._choice_action(choice)))
            y += 74
        widgets.draw_log(self.canvas, view_model, width - 320, 96, 304, height - 96 - 76, title="记录")
        label(self.canvas, 32, height - 56, "点击选项或用数字键 1-9", font=theme.FONT_SMALL, fill=theme.MUTED)

    # ---------- actions ----------
    def _card_action(self, card):
        return lambda: self.on_intent(intentlib.play_card(card.index))

    def _enemy_action(self, enemy):
        return lambda: self.on_intent(intentlib.select_target(enemy.eid))

    def _choice_action(self, choice):
        return lambda: self.on_intent(intentlib.choose_option(choice.index))

    # ---------- juice ----------
    def _spawn_damage_float(self, view_model, width) -> None:
        if self.last_hp is None or not self.animations:
            return
        delta = self.last_hp - view_model.hp
        if delta <= 0:
            return
        item = self.canvas.create_text(
            width - 235, 44, text=f"-{delta}", fill=theme.BAD, font=(theme.FONT_FAMILY, 15, "bold"), tags="float"
        )
        self.floats.append([item, 0])

    def tick(self) -> None:
        if not self.running:
            return
        for entry in list(self.floats):
            item, step = entry
            self.canvas.move(item, 0, -1.4)
            entry[1] = step + 1
            if step > 22:
                self.canvas.delete(item)
                self.floats.remove(entry)
        self.root.after(33, self.tick)

    def run(self) -> None:
        self.render()
        self.root.mainloop()
