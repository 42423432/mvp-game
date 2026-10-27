"""Render one pygame frame off-screen and save it as a PNG (no window needed)."""

import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.join(PROJECT_ROOT, ".pylibs"))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from frontend.port import build_port  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402


def settle_into_combat(presenter, rounds: int = 2) -> None:
    presenter.handle_intent(intents.choose_option(1))
    for _ in range(rounds):
        cards = [card for card in presenter.view_model().hand if card.playable]
        if cards:
            presenter.handle_intent(intents.play_card(cards[0].index))
        presenter.handle_intent(intents.end_turn())


def screen_presenter(screen: str, seed: int):
    """Park a presenter on a non-combat screen without a server or a network hop."""
    from backend.domain import game_state, mapgen
    from backend.service import projector
    from frontend.transport.fake_transport import FakeTransport
    from shared.contract import commands as cmdlib

    run = game_state.new_run("shot", "classic", seed)
    run.floor = 2
    run.gold = 150
    if screen == "shop":
        run.pending = {"nodes": [{"id": "f2-0", "kind": mapgen.SHOP, "floor": 2}]}
        run.screen = "map"
        game_state.apply_command(run, cmdlib.choose_option(0))
    elif screen == "reward":
        run.pending = {"reward_cards": ["cleave", "inflame", "body_slam"]}
        run.screen = "reward"
    elif screen == "event":
        run.pending = {"event_id": "altar"}
        run.screen = "event"
    elif screen == "map":
        run.screen = "map"
        run.pending = {"nodes": mapgen.node_choices(run, run.floor, 3)}
    else:
        raise SystemExit(f"unsupported screen for screenshots: {screen}")
    presenter = RunPresenter(FakeTransport(states=[projector.project(run)]))
    presenter.start("classic", seed)
    return presenter


def rare_hand_presenter(seed: int):
    """Park a run in combat with rare/uncommon cards so the rarity glow shows up in the shot."""
    from backend.domain import combat as combatus, game_state, mapgen
    from backend.domain.entities import CardInstance
    from backend.service import projector
    from frontend.transport.fake_transport import FakeTransport

    run = game_state.new_run("shot", "classic", seed)
    deck_ids = ("body_slam", "inflame", "whirlwind", "heavy_blade", "strike")
    run.deck = [CardInstance(run.next_uid(), card_id) for card_id in deck_ids]
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    combatus.start_combat(run, ["slime"], [])
    presenter = RunPresenter(FakeTransport(states=[projector.project(run)]))
    presenter.start("classic", seed)
    return presenter


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="var/pygame-combat.png")
    parser.add_argument("--screen", default="combat", choices=("combat", "map", "shop", "reward", "event", "rare_hand"))
    parser.add_argument("--mode", default="classic")
    parser.add_argument("--seed", type=int, default=21)
    args = parser.parse_args(argv)

    import pygame

    from legacy.pygameview.app import PygameApp

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    if args.screen == "rare_hand":
        presenter = rare_hand_presenter(args.seed)
    elif args.screen in ("shop", "reward", "map", "event"):
        presenter = screen_presenter(args.screen, args.seed)
    else:
        presenter = RunPresenter(build_port("inproc", "v1", "memory", "var"))
        presenter.start(args.mode, args.seed)
        if args.screen == "combat":
            settle_into_combat(presenter)

    app = PygameApp(presenter, headless=True)
    app.render_once(0.016)
    app.banner = None
    app.floats.clear()
    app.render_once(0.016)
    pygame.image.save(app.canvas, args.out)
    print(f"saved {args.out}")
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
