"""Render one frame to a PNG so layout can be reviewed without a human at the keyboard."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontend.port import build_port  # noqa: E402
from frontend.input import intents  # noqa: E402
from frontend.presenter.run_presenter import RunPresenter  # noqa: E402
from legacy.tkview.app import TkApp  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="var/screenshot.png")
    parser.add_argument("--mode", default="classic")
    parser.add_argument("--seed", type=int, default=21)
    parser.add_argument("--screen", default="combat", choices=("combat", "map"))
    args = parser.parse_args(argv)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    port = build_port("inproc", "v1", "memory", "var")
    presenter = RunPresenter(port)
    presenter.start(args.mode, args.seed)
    if args.screen == "combat":
        presenter.handle_intent(intents.choose_option(1))
        for _ in range(2):
            cards = [card for card in presenter.view_model().hand if card.playable]
            if cards:
                presenter.handle_intent(intents.play_card(cards[0].index))
        presenter.handle_intent(intents.end_turn())

    app = TkApp(presenter, animations=False)
    app.root.wm_attributes("-topmost", True)
    app.root.update_idletasks()
    app.render()
    app.root.update()
    app.root.after(120, lambda: None)
    app.root.update()

    from PIL import ImageGrab

    full = ImageGrab.grab()
    scale = full.size[0] / app.root.winfo_screenwidth()
    x = app.root.winfo_rootx()
    y = app.root.winfo_rooty()
    width = app.root.winfo_width()
    height = app.root.winfo_height()
    bbox = (
        int(x * scale),
        int(y * scale),
        int((x + width) * scale),
        int((y + height) * scale),
    )
    image = full.crop(bbox)
    image.save(args.out)
    app.running = False
    app.root.destroy()
    print(f"saved {args.out} {image.size} scale={scale:.2f} bbox={bbox}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
