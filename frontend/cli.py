"""Composition root for the terminal frontend.

This is the only frontend module allowed to import the backend: it assembles an
InprocTransport when the user asks for in-process play, and leaves the frontend package clean.
"""

import argparse
import json
import sys

from frontend.presenter.run_presenter import RunPresenter
from frontend.transport.adapters.v2_adapter import V2Adapter
from frontend.transport.http_transport import HttpTransport
from frontend.transport.inproc_transport import InprocTransport
from frontend.views.textview.app import TextView

API_PATHS = {"v1": "v1", "v1-on-v2": "v2", "v2": "v2"}


def force_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def build_port(target: str, backend_api: str, store: str, base_dir: str):
    """target is 'inproc' or an http base url; backend_api picks path + adapter."""
    api_path = API_PATHS[backend_api]
    if target == "inproc":
        from backend.api.router import make_direct
        from backend.server import build_registry

        registry = build_registry(store, base_dir)
        inner = InprocTransport(make_direct(registry, backend_api), api_path=api_path)
    else:
        inner = HttpTransport(target, api_path=api_path)
    return V2Adapter(inner) if backend_api == "v2" else inner


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card game terminal frontend")
    parser.add_argument("--api", default="inproc", help="'inproc' or http://host:port")
    parser.add_argument("--backend-api", default="v1", choices=tuple(API_PATHS))
    parser.add_argument("--store", default="memory", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--mode", default=None, choices=("classic", "daily", "endless"))
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--input", default="keyboard", choices=("keyboard", "scripted", "voice", "gesture"))
    parser.add_argument("--script", default=None, help="file with one terminal input per line")
    parser.add_argument("--json", action="store_true", help="print the final state DTO as JSON")
    args = parser.parse_args(argv)
    force_utf8_console()

    port = build_port(args.api, args.backend_api, args.store, args.base_dir)
    presenter = RunPresenter(port, input_mode=args.input)
    presenter.start(args.mode, args.seed)

    inputs = None
    if args.script:
        with open(args.script, encoding="utf-8") as handle:
            inputs = [line.rstrip("\n") for line in handle if line.strip()]
    elif args.input == "scripted":
        inputs = ["1", "1", "e", "1", "e", "q"]

    view = TextView(presenter, inputs=inputs)
    outcome = view.run()
    if args.json:
        print(json.dumps(presenter.state, ensure_ascii=False, sort_keys=True))
    else:
        print(f"结束：{outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
