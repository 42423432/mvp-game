"""Composition root for the MVVM web frontend.

One command starts both halves on the same origin:

  * the Python Model (backend.server.ApiServer, the same API the desktop views use)
  * a static server for frontend/webview that forwards /api/* to the Model

Same origin means the browser never needs CORS, and backend/ plus shared/ stay untouched —
which is exactly what the report claims: swap the frontend implementation, change no framework code.
"""

import argparse
import json
import math
import os
import queue as queuelib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest
from frontend.input.hand_pointer import PointerMailbox

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(PROJECT_ROOT, "frontend", "webview")
ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")

# Gesture bridge: camera clients POST labels here, the game page listens over SSE.
GESTURE_CLIENTS = []
GESTURE_LOCK = threading.Lock()
POINTER_CLIENTS = set()
POINTER_LOCK = threading.Lock()
POINTER_SEQUENCES = {}


def validate_pointer(data):
    if not isinstance(data, dict) or data.get('type') != 'pointer':
        raise ValueError('type must be pointer')
    if not isinstance(data.get('stream_id'), str) or not 1 <= len(data['stream_id']) <= 80:
        raise ValueError('stream_id must be a short string')
    seq = data.get('seq')
    if isinstance(seq, bool) or not isinstance(seq, int) or not 0 <= seq <= 2**53-1:
        raise ValueError('seq must be a non-negative safe integer')
    for field in ('timestamp_ms', 'x', 'y'):
        value = data.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f'{field} must be finite')
    if data['timestamp_ms'] < 0 or not 0 <= data['x'] <= 1 or not 0 <= data['y'] <= 1:
        raise ValueError('invalid time or coordinates')
    if data.get('phase') not in ('move', 'down', 'up', 'cancel'):
        raise ValueError('invalid phase')
    if type(data.get('tracking')) is not bool or type(data.get('pinched')) is not bool:
        raise ValueError('tracking and pinched must be booleans')
    if data['phase'] == 'down' and (not data['tracking'] or not data['pinched']):
        raise ValueError('down requires a tracked pinched hand')
    if data['phase'] == 'up' and (not data['tracking'] or data['pinched']):
        raise ValueError('up requires a tracked released hand')
    return {key: data[key] for key in ('type', 'stream_id', 'seq', 'timestamp_ms', 'x', 'y', 'phase', 'tracking', 'pinched')}


class WebHandler(SimpleHTTPRequestHandler):
    """Static files for the Vue app, with /assets/ and /api/ bridged to the project."""

    api_base = "http://127.0.0.1:8765"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def translate_path(self, path):
        clean = urlparse.unquote(urlparse.urlparse(path).path).replace('\\', '/')
        if clean.startswith("/assets/"):
            try:
                if '\x00' in clean:
                    return None
                root = os.path.realpath(ASSETS_DIR)
                candidate = os.path.realpath(os.path.join(root, clean[len("/assets/"):]))
                if os.path.normcase(os.path.commonpath([root, candidate])) == os.path.normcase(root):
                    return candidate
            except (OSError, ValueError):  # A different drive or malformed path is outside the root.
                pass
            return None
        return super().translate_path(path)

    def send_head(self):
        if self.translate_path(self.path) is None:
            self.send_error(403, "asset path must stay inside the asset directory")
            return None
        return super().send_head()

    def end_headers(self):
        # Static files change constantly while the frontend is being worked on. Heuristic
        # caching silently keeps serving the previous bundle, which makes an edit look like
        # "no change at all", so a dev server must forbid reuse outright.
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_GET(self):
        if urlparse.urlparse(self.path).path == '/pointer/stream':
            return self._pointer_stream()
        if self.path.startswith("/gesture/stream"):
            return self._gesture_stream()
        if self.path.startswith("/api/"):
            return self._proxy("GET")
        return super().do_GET()

    def do_POST(self):
        if urlparse.urlparse(self.path).path == '/pointer':
            return self._pointer_publish()
        if self.path.startswith("/gesture"):
            return self._gesture_publish()
        if self.path.startswith("/api/"):
            return self._proxy("POST")
        self.send_error(404, "only POST /api/* is proxied")

    def _pointer_answer(self, status, body):
        payload = json.dumps(body).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _pointer_publish(self):
        raw_length = self.headers.get('Content-Length', '0')
        if not raw_length.isdigit() or not 0 < int(raw_length) <= 16_384:
            return self._pointer_answer(400, {'error': 'invalid pointer body length'})
        try:
            frame = validate_pointer(json.loads(self.rfile.read(int(raw_length)).decode('utf-8')))
        except (ValueError, UnicodeError) as exc:
            return self._pointer_answer(400, {'error': str(exc)})
        with POINTER_LOCK:
            previous = POINTER_SEQUENCES.get(frame['stream_id'])
            accepted = previous is None or (frame['seq'] > previous[0] and frame['timestamp_ms'] >= previous[1])
            if accepted:
                if len(POINTER_SEQUENCES) >= 32 and frame['stream_id'] not in POINTER_SEQUENCES:
                    POINTER_SEQUENCES.pop(next(iter(POINTER_SEQUENCES)))
                POINTER_SEQUENCES[frame['stream_id']] = (frame['seq'], frame['timestamp_ms'])
                for mailbox in POINTER_CLIENTS:
                    mailbox.put(frame)
            count = len(POINTER_CLIENTS)
        return self._pointer_answer(202, {'ok': True, 'accepted': accepted, 'listeners': count})

    def _pointer_stream(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()
        mailbox = PointerMailbox()
        with POINTER_LOCK:
            POINTER_CLIENTS.add(mailbox)
        try:
            self.wfile.write(b': continuous pointer connected\n\n')
            self.wfile.flush()
            while True:
                frame = mailbox.get(timeout=5.)
                payload = (('data: '+json.dumps(frame)+'\n\n').encode('utf-8') if frame else b': heartbeat\n\n')
                self.wfile.write(payload)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with POINTER_LOCK:
                POINTER_CLIENTS.discard(mailbox)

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
    backend_thread = threading.Thread(target=backend.serve_forever, daemon=True)
    backend_thread.start()
    frontend = None
    try:
        WebHandler.api_base = backend.url()
        frontend = ThreadingHTTPServer(("127.0.0.1", args.port), WebHandler)
        url = f"http://127.0.0.1:{frontend.server_address[1]}/"
        print(f"Model    listening on {backend.url()}  api={args.backend_api} store={args.store}", flush=True)
        print(f"Frontend listening on {url}  (open it in a browser)", flush=True)
        frontend.serve_forever()
    except KeyboardInterrupt:
        print("bye", flush=True)
    finally:
        if frontend is not None:
            frontend.server_close()
        backend.shutdown()
        backend_thread.join(timeout=5)
        backend.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
