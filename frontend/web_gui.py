"""Composition root for the MVVM web frontend.

One command starts both halves on the same origin:

  * the Python Model (backend.server.ApiServer, the same API the desktop views use)
  * a static server for frontend/webview that forwards /api/* to the Model

Same origin means the browser never needs CORS, and backend/ plus shared/ stay untouched —
which is exactly what the report claims: swap the frontend implementation, change no framework code.
"""

import argparse
import json
import os
import queue as queuelib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(PROJECT_ROOT, "frontend", "webview")
ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")

# Gesture bridge: camera clients POST labels here, the game page listens over SSE.
GESTURE_CLIENTS = []
GESTURE_LOCK = threading.Lock()


class WebHandler(SimpleHTTPRequestHandler):
    """Static files for the Vue app, with /assets/ and /api/ bridged to the project."""

    api_base = "http://127.0.0.1:8765"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def translate_path(self, path):
        clean = urlparse.urlparse(path).path
        if clean.startswith("/assets/"):
            return os.path.join(ASSETS_DIR, clean[len("/assets/"):])
        return super().translate_path(path)

    def end_headers(self):
        # Static files change constantly while the frontend is being worked on. Heuristic
        # caching silently keeps serving the previous bundle, which makes an edit look like
        # "no change at all", so a dev server must forbid reuse outright.
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/gesture/stream"):
            return self._gesture_stream()
        if self.path.startswith("/api/"):
            return self._proxy("GET")
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/gesture"):
            return self._gesture_publish()
        if self.path.startswith("/api/"):
            return self._proxy("POST")
        self.send_error(404, "only POST /api/* is proxied")

    def _gesture_publish(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.send_error(400, "gesture body must be JSON")
        gesture = str(data.get("gesture") or "").strip()
        if not gesture:
            return self.send_error(400, "gesture is required")
        event = {
            "gesture": gesture,
            "confidence": float(data.get("confidence", 1.0)),
        }
        payload = ("data: " + json.dumps(event, ensure_ascii=False) + "\n\n").encode("utf-8")
        with GESTURE_LOCK:
            targets = list(GESTURE_CLIENTS)
        for client in targets:
            client.put(payload)
        answer = json.dumps({"ok": True, "listeners": len(targets)}).encode("utf-8")
        self.send_response(202)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(answer)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(answer)

    def _gesture_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        client = queuelib.Queue()
        with GESTURE_LOCK:
            GESTURE_CLIENTS.append(client)
        try:
            self.wfile.write(b": gesture bridge connected\n\n")
            self.wfile.flush()
            while True:
                try:
                    payload = client.get(timeout=15)
                except queuelib.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(payload)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with GESTURE_LOCK:
                try:
                    GESTURE_CLIENTS.remove(client)
                except ValueError:
                    pass

    def _proxy(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        request = urlrequest.Request(
            self.api_base + self.path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        try:
            with urlrequest.urlopen(request, timeout=15) as response:
                payload, status = response.read(), response.status
        except urlerror.HTTPError as exc:  # the Model answered with a contract error
            payload, status = exc.read(), exc.code
        except Exception as exc:  # noqa: BLE001 - a dead backend must not kill the page
            payload = json.dumps(
                {"error": {"code": "transport", "message": f"{type(exc).__name__}: {exc}"}}
            ).encode("utf-8")
            status = 502

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):  # keep the console readable
        pass


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card Depths — MVVM web frontend")
    parser.add_argument("--port", type=int, default=8090, help="where the browser connects")
    parser.add_argument("--api-port", type=int, default=8765, help="port for the Python Model")
    parser.add_argument("--store", default="json", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--backend-api", default="v1", choices=("v1", "v2", "v1-on-v2"))
    args = parser.parse_args(argv)

    sys.path.insert(0, PROJECT_ROOT)
    from backend.server import port_in_use, serve  # the composition root owns this coupling

    for role, candidate, flag in (
        ("Model", args.api_port, "--api-port"),
        ("Frontend", args.port, "--port"),
    ):
        if port_in_use("127.0.0.1", candidate):
            # Windows binds anyway and the browser talks to the older process instead, so refuse
            print(
                f"{role} port {candidate} already answers on this host, so an older process owns it "
                f"(binding anyway would serve that process's replies). Stop it, or pass {flag} to pick another.",
                file=sys.stderr,
                flush=True,
            )
            return 2

    backend = serve("127.0.0.1", args.api_port, args.store, args.base_dir, args.backend_api)
    threading.Thread(target=backend.serve_forever, daemon=True).start()

    WebHandler.api_base = f"http://127.0.0.1:{args.api_port}"
    frontend = ThreadingHTTPServer(("127.0.0.1", args.port), WebHandler)
    url = f"http://127.0.0.1:{frontend.server_address[1]}/"
    print(f"Model    listening on {backend.url()}  api={args.backend_api} store={args.store}", flush=True)
    print(f"Frontend listening on {url}  (open it in a browser)", flush=True)
    try:
        frontend.serve_forever()
    except KeyboardInterrupt:
        print("bye", flush=True)
    finally:
        frontend.server_close()
        backend.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
