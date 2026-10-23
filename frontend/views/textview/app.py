"""Terminal view: reads lines, emits intents. Playable and scriptable."""

from frontend.input import intents as intentlib
from frontend.presenter.run_presenter import RunPresenter
from frontend.transport.errors import TransportError

from .render import render


def parse_line(raw: str, view_model) -> object:
    """Terminal key map: numbers pick a hand card or a choice, e ends the turn, t cycles target."""
    text = (raw or "").strip().lower()
    if not text:
        return None
    if text in ("q", "quit", "exit"):
        return intentlib.pause()
    if text in ("c", "cancel"):
        return intentlib.cancel()
    if text in ("y", "yes", "ok", "confirm"):
        return intentlib.confirm()
    if text in ("e", "end", "space"):
        return intentlib.end_turn()
    if text == "t":
        enemies = [enemy for enemy in view_model.enemies if enemy.alive]
        if not enemies:
            return None
        current = next((index for index, enemy in enumerate(enemies) if enemy.index == view_model.hud.get("target", 1)), 0)
        return intentlib.select_target(enemies[(current + 1) % len(enemies)].eid)
    if text.isdigit():
        number = int(text)
        if view_model.screen == "combat":
            return intentlib.play_card(number)
        return intentlib.choose_option(number)
    return None


class TextView:
    name = "textview"

    def __init__(self, presenter: RunPresenter, inputs=None, out=print, echo_prompt: bool = True):
        self.presenter = presenter
        self.inputs = list(inputs) if inputs is not None else None
        self.out = out
        self.echo_prompt = echo_prompt
        self._pending_inputs = list(inputs) if inputs is not None else None

    def render(self, view_model=None) -> str:
        return render(view_model or self.presenter.view_model())

    def _next_line(self) -> str:
        if self._pending_inputs is not None:
            if not self._pending_inputs:
                return "q"
            return self._pending_inputs.pop(0)
        try:
            return input("> ")
        except (EOFError, KeyboardInterrupt):
            return "q"

    def run(self, max_steps: int = 500) -> str:
        steps = 0
        while steps < max_steps:
            steps += 1
            view_model = self.presenter.view_model()
            self.out(self.render(view_model))
            raw = self._next_line()
            if self._pending_inputs is not None:
                self.out(f"> {raw}")
            intent = parse_line(raw, view_model)
            if intent is None:
                continue
            result = self.presenter.handle_intent(intent)
            if result.get("quit"):
                return "quit"
            if self.presenter.view_model().outcome in ("victory", "defeat"):
                final = self.presenter.view_model()
                if final.screen in ("victory", "defeat"):
                    if self._pending_inputs is not None and not self._pending_inputs:
                        self.out(self.render(final))
                        return final.outcome
            if self._pending_inputs is not None and not self._pending_inputs:
                self.out(self.render(self.presenter.view_model()))
                return self.presenter.view_model().outcome or "stopped"
        return "max-steps"
