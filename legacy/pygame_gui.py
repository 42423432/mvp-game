"""Composition root for the pygame frontend.

The optional dependency lives in <project>/.pylibs so the sandboxed environment can install it
without pip temp-dir tricks; the zero-dependency tkinter view keeps working regardless.
"""

import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bootstrap_pylibs() -> None:
    candidate = os.path.join(PROJECT_ROOT, ".pylibs")
    if os.path.isdir(candidate) and candidate not in sys.path:
        sys.path.insert(0, candidate)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card game pygame frontend")
    parser.add_argument("--api", default="inproc", help="'inproc' or http://host:port")
    parser.add_argument("--backend-api", default="v1", choices=("v1", "v1-on-v2", "v2"))
    parser.add_argument("--store", default="json", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--mode", default=None, choices=("classic", "daily", "endless"))
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--input", default="keyboard")
    args = parser.parse_args(argv)

    bootstrap_pylibs()
    try:
        import pygame  # noqa: F401
    except ModuleNotFoundError:
        project_python = sys.executable
        print(
            "pygame 未安装。运行：python tools/install_pylib.py pygame-ce"
            f"（当前解释器：{project_python}）",
            file=sys.stderr,
        )
        return 2

    from frontend.port import build_port
    from frontend.presenter.run_presenter import RunPresenter
    from legacy.pygameview.app import PygameApp

    port = build_port(args.api, args.backend_api, args.store, args.base_dir)
    presenter = RunPresenter(port, input_mode=args.input)
    PygameApp(presenter, seed=args.seed, mode=args.mode, base_dir=args.base_dir).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
