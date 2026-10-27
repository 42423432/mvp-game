"""Composition root for the tkinter frontend."""

import argparse
import sys

from frontend.port import API_PATHS, build_port
from frontend.presenter.run_presenter import RunPresenter
from legacy.tkview.app import TkApp


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card game tkinter frontend")
    parser.add_argument("--api", default="inproc", help="'inproc' or http://host:port")
    parser.add_argument("--backend-api", default="v1", choices=tuple(API_PATHS))
    parser.add_argument("--store", default="memory", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--mode", default=None, choices=("classic", "daily", "endless"))
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--input", default="keyboard", choices=("keyboard", "voice", "gesture", "scripted"))
    parser.add_argument("--no-animations", action="store_true")
    args = parser.parse_args(argv)

    port = build_port(args.api, args.backend_api, args.store, args.base_dir)
    presenter = RunPresenter(port, input_mode=args.input)
    presenter.start(args.mode, args.seed)
    app = TkApp(presenter, animations=not args.no_animations)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
