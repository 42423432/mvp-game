"""One-command demo: a bot plays a real run in the pygame window; press any key to take over.

    python tools/demo.py                 # auto-play in a window, any key pauses the bot
    python tools/demo.py --seed 21 --mode endless
    python tools/demo.py --headless --frames var/demo_frames --max-steps 40

The bot drives the same presenter the keyboard drives, so taking over changes nothing about the
state machine: every action still travels as a contract command.
"""

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, ".pylibs"))

from frontend.input import intents as intentlib  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.fake_transport import FakeTransport  # noqa: E402

STEP_SECONDS = 0.55


class DemoBot:
    """A tiny view-model-driven policy: good enough to show the game, honest about the API."""

    def __init__(self, presenter):
        self.presenter = presenter
        self.done = False

    def _first_alive(self, view_model):
        return next((enemy.eid for enemy in view_model.enemies if enemy.alive), None)

    def step(self) -> bool:
        """Return True when an action was taken."""
        view_model = self.presenter.view_model()
        screen = view_model.screen

        if screen in ("victory", "defeat"):
            self.done = True
            return False

        if screen == "combat":
            target = self._first_alive(view_model)
            if view_model.hp < view_model.max_hp * 0.45 and view_model.potions:
                usable = next((item for item in view_model.potions if item.get("usable", True)), None)
                if usable is not None:
                    self.presenter.handle_intent(
                        intentlib.use_potion(usable["index"] + 1, target, usable["id"])
                    )
                    return True
            card = next((item for item in view_model.hand if item.playable), None)
            if card is not None:
                if getattr(card, "targeted", False):
                    self.presenter.handle_intent(intentlib.select_target(target))
                self.presenter.handle_intent(intentlib.play_card(card.uid, target))
                return True
            self.presenter.handle_intent(intentlib.end_turn())
            return True

        if view_model.choices:
            affordable = [item for item in view_model.choices if getattr(item, "enabled", True)]
            if screen == "shop":
                pick = affordable[-1] if affordable else None
            else:
                pick = affordable[0] if affordable else None
            if pick is not None:
                self.presenter.handle_intent(intentlib.choose_option(pick.index))
                return True
        return False


def build_presenter(mode: str, seed: int):
    from frontend.cli import build_port

    presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
    presenter.start(mode, seed)
    return presenter


def run_headless(args) -> int:
    """Render N frames to PNG so the same run can become a GIF or a doc screenshot."""
    import pygame

    from frontend.views.pygameview.app import PygameApp

    os.makedirs(args.frames, exist_ok=True)
    presenter = build_presenter(args.mode, args.seed)
    app = PygameApp(presenter, headless=True)
    bot = DemoBot(presenter)

    frames = 0
    app.render_once(0.016)
    app.banner = None
    for step in range(args.max_steps):
        if not bot.done:
            bot.step()
        for _ in range(6):
            app.render_once(0.05)
        pygame.image.save(app.canvas, os.path.join(args.frames, f"frame_{frames:03d}.png"))
        frames += 1
        if bot.done:
            break
    print(f"saved {frames} frame(s) to {args.frames}")
    pygame.quit()
    return 0


def run_window(args) -> int:
    import pygame

    from frontend.views.pygameview.app import PygameApp
    from frontend.views.pygameview import theme

    presenter = build_presenter(args.mode, args.seed)
    app = PygameApp(presenter)
    bot = DemoBot(presenter)

    pygame.display.set_caption("Card Depths - demo (any key = take over)")
    clock = pygame.time.Clock()
    auto = not args.manual
    accumulator = 0.0
    running = True

    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.KEYDOWN:
                auto = False
                app.handle_event(event)
            else:
                app.handle_event(event)

        if auto and not bot.done:
            accumulator += dt
            if accumulator >= args.interval:
                accumulator = 0.0
                bot.step()

        app.render_once(dt)
        pygame.display.flip()

    theme.reset_caches()
    pygame.quit()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="auto-playing demo of Card Depths")
    parser.add_argument("--mode", default="classic", choices=("classic", "daily", "endless"))
    parser.add_argument("--seed", type=int, default=21)
    parser.add_argument("--interval", type=float, default=STEP_SECONDS, help="seconds between bot actions")
    parser.add_argument("--manual", action="store_true", help="start with the bot paused")
    parser.add_argument("--headless", action="store_true", help="render frames instead of opening a window")
    parser.add_argument("--frames", default="var/demo_frames")
    parser.add_argument("--max-steps", type=int, default=40)
    args = parser.parse_args(argv)

    return run_headless(args) if args.headless else run_window(args)


if __name__ == "__main__":
    raise SystemExit(main())
