"""Render one pygame frame off-screen and save it as a PNG (no window needed)."""

import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, ".pylibs"))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from frontend.cli import build_port  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402


def settle_into_combat(presenter, rounds: int = 2) -> None:
    presenter.handle_intent(intents.choose_option(1))
    for _ in range(rounds):
        cards = [card for card in presenter.view_model().hand if card.playable]
        if cards:
            presenter.handle_intent(intents.play_card(cards[0].index))
        presenter.handle_intent(intents.end_turn())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="var/pygame-combat.png")
    parser.add_argument("--screen", default="combat", choices=("combat", "map"))
    parser.add_argument("--mode", default="classic")
    parser.add_argument("--seed", type=int, default=21)
    args = parser.parse_args(argv)

    import pygame

    from frontend.views.pygameview.app import PygameApp

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
    presenter.start(args.mode, args.seed)
    if args.screen == "combat":
        settle_into_combat(presenter)

    app = PygameApp(presenter, headless=True)
    app.render_once(0.016)
    app.render_once(0.016)
    pygame.image.save(app.canvas, args.out)
    print(f"saved {args.out}")
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
