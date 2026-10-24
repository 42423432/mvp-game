"""Keyboard/mouse input: the terminal key map plus the tkinter binder.

Both views share one key map so a key means the same thing in the terminal and in the window.
"""

from . import intents as intentlib

END_KEYS = ("e", "end", "space", " ")
CONFIRM_KEYS = ("y", "yes", "ok", "confirm", "enter")
CANCEL_KEYS = ("c", "cancel", "esc", "escape")
QUIT_KEYS = ("q", "quit", "exit")
TARGET_KEYS = ("t", "tab")


def cycle_target(view_model):
    enemies = [enemy for enemy in (view_model.enemies or []) if enemy.alive]
    if not enemies:
        return None
    current = (view_model.hud or {}).get("target", 1)
    position = next((index for index, enemy in enumerate(enemies) if enemy.index == current), 0)
    return intentlib.select_target(enemies[(position + 1) % len(enemies)].eid)


def intent_from_text(raw: str, view_model):
    """Terminal key map: numbers pick a hand card or a choice."""
    text = (raw or "").strip().lower()
    if not text:
        return None
    if text in QUIT_KEYS:
        return intentlib.pause()
    if text in CANCEL_KEYS:
        return intentlib.cancel()
    if text in CONFIRM_KEYS:
        return intentlib.confirm()
    if text in END_KEYS:
        return intentlib.end_turn()
    if text in TARGET_KEYS:
        return cycle_target(view_model)
    if text.startswith("p") and text[1:].isdigit() and int(text[1:]) > 0:
        return intentlib.use_potion(int(text[1:]))
    if text.isdigit() and int(text) > 0:
        number = int(text)
        if view_model.screen == "combat":
            return intentlib.play_card(number)
        return intentlib.choose_option(number)
    return None


class TkKeyBinder:
    """Binds a tkinter widget to the same key map. Used by the tkinter view."""

    def __init__(self, widget, sink, view_model_provider):
        self.widget = widget
        self.sink = sink
        self.view_model_provider = view_model_provider
        self.name = "keyboard"

    def capabilities(self) -> dict:
        return {"available": True, "detail": "键盘：1-9 出牌/选择，e 结束回合，t 换目标，y 确认，c 取消，q 退出"}

    def bind(self) -> None:
        self.widget.bind_all("<Key>", self._on_key)

    def unbind(self) -> None:
        try:
            self.widget.unbind_all("<Key>")
        except Exception:  # noqa: BLE001 - unbinding a destroyed widget is not an error
            pass

    def _on_key(self, event):
        raw = (event.char or "").lower()
        if event.keysym in ("Return", "KP_Enter"):
            raw = "enter"
        elif event.keysym in ("Escape",):
            raw = "esc"
        elif event.keysym in ("Tab",):
            raw = "tab"
        elif event.keysym in ("space",):
            raw = "space"
        intent = intent_from_text(raw, self.view_model_provider())
        if intent is not None:
            self.sink(intent)
            return "break"
        return None
