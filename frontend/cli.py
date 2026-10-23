"""Composition root for the terminal frontend.

This is the only frontend module allowed to import the backend: it assembles an
InprocTransport when the user asks for in-process play, and leaves the frontend package clean.
"""

import argparse
import json
import sys

from frontend.input.keyboard import intent_from_text
from frontend.input.voice import FileTranscript, intent_from_transcript
from frontend.presenter.run_presenter import RunPresenter
from frontend.transport.adapters.v2_adapter import V2Adapter
from frontend.transport.http_transport import HttpTransport
from frontend.transport.inproc_transport import InprocTransport
from frontend.views.textview.app import TextView
from frontend.views.textview.render import render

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


def run_gesture_replay(presenter, frames_path: str, out=print) -> str:
    """Replay a recorded gesture clip through the real mapper and stabiliser."""
    from frontend.input.gesture import FileFrameSource, GestureInput

    from frontend.input import intents as intentlib

    for _ in range(3):
        if presenter.view_model().screen == "combat":
            break
        presenter.handle_intent(intentlib.choose_option(1))
    if presenter.view_model().screen != "combat":
        out("当前没走到战斗节点，手势回放没有可作用的界面（可换个 --seed 或先手动进战斗）")
    collected = []
    GestureInput(FileFrameSource.from_file(frames_path)).start(collected.append)
    presenter.input_mode = "gesture"
    out(render(presenter.view_model()))
    for intent in collected:
        presenter.handle_intent(intent)
    out(render(presenter.view_model()))
    return presenter.view_model().outcome or f"回放 {len(collected)} 个手势意图"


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
    parser.add_argument("--transcript", default=None, help="voice: file with one recognised sentence per line")
    parser.add_argument("--gesture-file", default="fixtures/gestures/attack.json", help="gesture: recorded frame file")
    parser.add_argument("--json", action="store_true", help="print the final state DTO as JSON")
    args = parser.parse_args(argv)
    force_utf8_console()

    port = build_port(args.api, args.backend_api, args.store, args.base_dir)
    presenter = RunPresenter(port, input_mode=args.input)
    presenter.start(args.mode, args.seed)

    if args.input == "gesture":
        outcome = run_gesture_replay(presenter, args.gesture_file)
        if args.json:
            print(json.dumps(presenter.state, ensure_ascii=False, sort_keys=True))
        else:
            print(f"结束：{outcome}")
        return 0

    line_to_intent = intent_from_text
    inputs = None
    if args.input == "voice":
        source = FileTranscript.from_file(args.transcript) if args.transcript else FileTranscript(["确认"])
        inputs = [text for text, _ in source.lines()]
        line_to_intent = intent_from_transcript
        presenter.input_mode = "voice"
    elif args.input == "scripted":
        if args.script:
            with open(args.script, encoding="utf-8") as handle:
                inputs = [line.rstrip("\n") for line in handle if line.strip()]
        else:
            inputs = ["1", "1", "e", "1", "e", "q"]

    view = TextView(presenter, inputs=inputs, line_to_intent=line_to_intent)
    outcome = view.run()
    if args.json:
        print(json.dumps(presenter.state, ensure_ascii=False, sort_keys=True))
    else:
        print(f"结束：{outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
