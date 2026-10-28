"""HTTP transport. `python -m backend.server --port 8765 --store json --api v1`."""

import argparse
import json
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shared.contract.errors import ContractError, ErrorCode

from .api import router
from .service.session import SessionRegistry
from .service.stores import build_store

STATUS_BY_CODE = {
    ErrorCode.BAD_REQUEST: 400,
    ErrorCode.SESSION_NOT_FOUND: 404,
    ErrorCode.ILLEGAL_MOVE: 409,
    ErrorCode.VERSION_MISMATCH: 426,
    ErrorCode.INTERNAL: 500,
}


class ApiServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, registry, api_mode: str):
        self.registry = registry
        self.api_mode = api_mode
        self.expected_path = router.api_path_for(api_mode)
        self.quiet = True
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

    MAX_BODY = 1_000_000

    def _body(self) -> dict:
        raw_length = (self.headers.get("Content-Length") or "0").strip()
        if not raw_length.isdigit():
            raise ContractError(ErrorCode.BAD_REQUEST, f"invalid Content-Length: {raw_length!r}")
        length = int(raw_length)
        if length > self.MAX_BODY:
            raise ContractError(ErrorCode.BAD_REQUEST, f"body too large: {length} bytes")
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
        except Exception as exc:  # noqa: BLE001 - the transport must never crash the server
            self._send(500, {"error": {"code": ErrorCode.INTERNAL, "message": f"{type(exc).__name__}: {exc}"}})

    def _dispatch(self, method: str):
        body = self._body() if method == "POST" else None
        result = router.dispatch(self.server.registry, self.server.api_mode, method, self.path, body)
        return 200, result


def build_registry(store_name: str, base_dir: str) -> SessionRegistry:
    return SessionRegistry(build_store(store_name, base_dir))


def port_in_use(host: str, port: int, timeout: float = 0.2) -> bool:
    """True when something already answers on host:port.

    Windows lets a second bind succeed on a port another process already owns (SO_REUSEADDR),
    and connections keep going to the older one — so a "healthy" server can answer with a
    stranger's replies. Probing first turns that silent mix-up into one line of output.
    """
    if port == 0:  # 0 means "pick a free port", which is the whole point of not probing
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(timeout)
        return probe.connect_ex((host, port)) == 0


def serve(host: str, port: int, store: str, base_dir: str, api_mode: str, quiet: bool = True) -> ApiServer:
    registry = build_registry(store, base_dir)
    server = ApiServer((host, port), registry, api_mode)
    server.quiet = quiet
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Card game backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="0 picks a free port and prints it")
    parser.add_argument("--store", default="memory", choices=("memory", "json", "sqlite"))
    parser.add_argument("--base-dir", default="var")
    parser.add_argument("--api", default="v1", choices=("v1", "v2", "v1-on-v2"))
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if port_in_use(args.host, args.port):
        print(
            f"port {args.port} already answers on {args.host}: another process owns it. "
            "Stop it, or pick a free port with --port 0.",
            file=sys.stderr,
            flush=True,
        )
        return 2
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
