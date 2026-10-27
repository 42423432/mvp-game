"""Terminal view: reads lines, emits intents. Playable and scriptable."""

from frontend.input.keyboard import intent_from_text
from frontend.presenter.run_presenter import RunPresenter

from .render import render

parse_line = intent_from_text


class TextView:
    name = "textview"

    def __init__(self, presenter: RunPresenter, inputs=None, out=print, echo_prompt: bool = True, line_to_intent=None):
        self.presenter = presenter
        self.inputs = list(inputs) if inputs is not None else None
        self.out = out
        self.echo_prompt = echo_prompt
        self.line_to_intent = line_to_intent or parse_line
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
            intent = self.line_to_intent(raw, view_model)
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
