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
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, ".pylibs"))

from frontend.input import intents as intentlib  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from frontend.transport.fake_transport import FakeTransport  # noqa: E402

STEP_SECONDS = 0.55


class DemoBot:
    """A small but sensible policy: heal at campfires, buy what it can afford, kill the weakest enemy first.

    It reads only the ViewModel, which is the point: anything a player can see, a bot can act on,
    and every action still travels through the same intent pipeline as the keyboard.
    """

    def __init__(self, presenter):
        self.presenter = presenter
        self.done = False

    def _act(self, intent) -> bool:
        self.presenter.handle_intent(intent)
        return True

    @staticmethod
    def _weakest(view_model):
        alive = [enemy for enemy in view_model.enemies if enemy.alive]
        if not alive:
            return None
        return min(alive, key=lambda enemy: enemy.hp)

    @staticmethod
    def _hybrid(view_model):
        return view_model.hp / max(1, view_model.max_hp)

    def _combat(self, view_model) -> bool:
        target = self._weakest(view_model)
        if target is None:
            return False

        # potions before committing to a losing turn
        if self._hybrid(view_model) < 0.5 and view_model.potions:
            usable = next((item for item in view_model.potions if item.get("usable", True)), None)
            if usable is not None and usable.get("id") in ("heal", "guard"):
                return self._act(intentlib.use_potion(usable["index"] + 1, target.eid, usable["id"]))

        playable = [item for item in view_model.hand if item.playable]
        if playable:
            # attacks first so the weakest enemy dies before it acts again
            playable.sort(key=lambda item: (0 if item.kind == "攻击" else 1, item.cost))
            card = playable[0]
            if getattr(card, "targeted", False):
                self.presenter.handle_intent(intentlib.select_target(target.eid))
            return self._act(intentlib.play_card(card.uid, target.eid))

        return self._act(intentlib.end_turn())

    def _choices(self, view_model) -> bool:
        options = [item for item in view_model.choices if getattr(item, "enabled", True)]
        if not options:
            return False
        screen = view_model.screen

        if screen == "campfire":
            low = self._hybrid(view_model) < 0.75
            for option in options:
                label = option.label or ""
                if low and ("休息" in label or "回" in label):
                    return self._act(intentlib.choose_option(option.index))
                if not low and ("升级" in label or "锻造" in label):
                    return self._act(intentlib.choose_option(option.index))
            return self._act(intentlib.choose_option(options[0].index))

        if screen == "shop":
            buyable = [item for item in options if item.kind not in ("leave", "skip") and item.kind != "remove"]
            if buyable and view_model.gold >= 35:
                return self._act(intentlib.choose_option(buyable[0].index))
            return self._act(intentlib.choose_option(options[-1].index))

        if screen == "event":
            cheapest = options[0]
            return self._act(intentlib.choose_option(cheapest.index))

        return self._act(intentlib.choose_option(options[0].index))

    def step(self) -> bool:
        """Return True when an action was taken."""
        view_model = self.presenter.view_model()
        screen = view_model.screen

        if screen in ("victory", "defeat"):
            self.done = True
            return False
        if screen == "combat":
            return self._combat(view_model)
        if view_model.choices:
            return self._choices(view_model)
        return False


def build_presenter(mode: str, seed: int):
    from frontend.port import build_port

    presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
    presenter.start(mode, seed)
    return presenter


def run_headless(args) -> int:
    """Render N frames to PNG so the same run can become a GIF or a doc screenshot."""
    import pygame

    from legacy.pygameview.app import PygameApp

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


def describe_result(presenter) -> str:
    view_model = presenter.view_model()
    return (
        f"result: {view_model.screen}  floor {view_model.subtitle}  hp {view_model.hp}/{view_model.max_hp}  "
        f"gold {view_model.gold}  deck {view_model.deck_size}  relics {len(view_model.relics)}"
    )


def run_window(args) -> int:
    import pygame

    from legacy.pygameview.app import PygameApp
    from legacy.pygameview import theme

    presenter = build_presenter(args.mode, args.seed)
    app = PygameApp(presenter)
    bot = DemoBot(presenter)

    pygame.display.set_caption("Card Depths - demo (any key = take over)")
    clock = pygame.time.Clock()
    auto = not args.manual
    accumulator = 0.0
    finished_at = None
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

        if args.exit_on_finish and bot.done:
            if finished_at is None:
                finished_at = time.monotonic()
                print(describe_result(presenter))
            elif time.monotonic() - finished_at >= args.finish_hold:
                running = False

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
    parser.add_argument("--exit-on-finish", action="store_true", help="close the window a few seconds after the run ends")
    parser.add_argument("--finish-hold", type=float, default=3.0, help="seconds to keep the final screen visible")
    args = parser.parse_args(argv)

    return run_headless(args) if args.headless else run_window(args)


if __name__ == "__main__":
    raise SystemExit(main())
