"""HTTP transport. `python -m backend.server --port 8765 --store json --api v1`."""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from shared.contract import commands as cmdlib
from shared.contract.errors import ContractError, ErrorCode

from .api import compat_v1_on_v2, v1, v2
from .service.session import SessionRegistry
from .service.stores import build_store

HANDLERS = {"v1": v1, "v2": v2, "v1-on-v2": compat_v1_on_v2}

STATUS_BY_CODE = {
    ErrorCode.BAD_REQUEST: 400,
    ErrorCode.SESSION_NOT_FOUND: 404,
    ErrorCode.ILLEGAL_MOVE: 409,
    ErrorCode.VERSION_MISMATCH: 426,
    ErrorCode.INTERNAL: 500,
}

VERSION_PATH = {"v1": "v1", "v2": "v2", "v1-on-v2": "v2"}


class ApiServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, registry, api_mode: str):
        self.registry = registry
        self.api_mode = api_mode
        self.handler = HANDLERS[api_mode]
        self.expected_path = VERSION_PATH[api_mode]
        super().__init__(address, ApiHandler)

    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"


class ApiHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if not getattr(self.server, "quiet", True):
            super().log_message(fmt, *args)

    def _send(self, status: int, body: dict) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ContractError(ErrorCode.BAD_REQUEST, f"invalid JSON body: {exc}") from exc
        return parsed if isinstance(parsed, dict) else {}

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def _route(self, method: str) -> None:
        try:
            self._send(*self._dispatch(method))
        except ContractError as exc:
            self._send(STATUS_BY_CODE.get(exc.code, 400), exc.to_dict())
        except BrokenPipeError:
            pass
        except Exception as exc:  # noqa: BLE001 - transport must never crash the server
            self._send(500, {"error": {"code": ErrorCode.INTERNAL, "message": f"{type(exc).__name__}: {exc}"}})

    def _dispatch(self, method: str):
        server = self.server
        parts = [part for part in urlparse(self.path).path.split("/") if part]
        if len(parts) < 2 or parts[0] != "api":
            raise ContractError(ErrorCode.BAD_REQUEST, "unknown path; expected /api/v1/...")
        version, resource, *rest = parts[1:]
        if version != server.expected_path:
            raise ContractError(
                ErrorCode.VERSION_MISMATCH,
                f"server speaks /api/{server.expected_path}; client used /api/{version}",
            )
        handler = server.handler
        registry = server.registry
        if resource == "health" and method == "GET":
            return 200, handler.health(registry)
        if resource != "sessions":
            raise ContractError(ErrorCode.BAD_REQUEST, f"unknown resource: {resource}")
        if method == "POST" and not rest:
            body = self._body()
            mode = body.get("mode")
            seed = body.get("seed")
            if mode is not None and not isinstance(mode, str):
                raise ContractError(ErrorCode.BAD_REQUEST, "mode must be a string")
            return 200, handler.create(registry, mode, seed)
        if not rest:
            raise ContractError(ErrorCode.BAD_REQUEST, "missing session id")
        session_id = rest[0]
        action = rest[1] if len(rest) > 1 else None
        if method == "GET" and action == "state":
            return 200, handler.state(registry, session_id)
        if method == "POST" and action == "commands":
            return 200, handler.command(registry, session_id, self._body())
        raise ContractError(ErrorCode.BAD_REQUEST, f"unknown action: {method} {self.path}")


def build_registry(store_name: str, base_dir: str) -> SessionRegistry:
    return SessionRegistry(build_store(store_name, base_dir))


def serve(host: str, port: int, store: str, base_dir: str, api_mode: str, quiet: bool = True):
    registry = build_registry(store, base_dir)
    server = ApiServer((host, port), registry, api_mode)
    server.quiet = quiet
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card game backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--store", default="memory", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--api", default="v1", choices=("v1", "v2", "v1-on-v2"))
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    server = serve(args.host, args.port, args.store, args.base_dir, args.api, not args.verbose)
    print(f"backend listening on {server.url()}  api={args.api} store={args.store}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
