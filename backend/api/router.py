"""Path routing shared by the HTTP transport and the in-process transport.

Keeping it here means HTTP and inproc run the exact same handlers - the frontend cannot
distinguish them, which is what the transport-equivalence test asserts.
"""

from urllib.parse import urlparse

from shared.contract.errors import ContractError, ErrorCode

from . import compat_v1_on_v2, v1, v2

HANDLERS = {"v1": v1, "v2": v2, "v1-on-v2": compat_v1_on_v2}
VERSION_PATH = {"v1": "v1", "v2": "v2", "v1-on-v2": "v2"}
API_MODES = tuple(HANDLERS)


def api_path_for(api_mode: str) -> str:
    if api_mode not in VERSION_PATH:
        raise KeyError(f"unknown api mode: {api_mode}")
    return VERSION_PATH[api_mode]


def dispatch(registry, api_mode: str, method: str, path: str, body=None) -> dict:
    handler = HANDLERS[api_mode]
    expected = VERSION_PATH[api_mode]
    parts = [part for part in urlparse(path).path.split("/") if part]
    if len(parts) < 2 or parts[0] != "api":
        raise ContractError(ErrorCode.BAD_REQUEST, "unknown path; expected /api/<version>/...")
    version, resource, *rest = parts[1:]
    if version != expected:
        raise ContractError(
            ErrorCode.VERSION_MISMATCH,
            f"server speaks /api/{expected}; client used /api/{version}",
        )
    if resource == "health" and method == "GET":
        return handler.health(registry)
    if resource != "sessions":
        raise ContractError(ErrorCode.BAD_REQUEST, f"unknown resource: {resource}")
    if method == "POST" and not rest:
        payload = body or {}
        mode = payload.get("mode")
        if mode is not None and not isinstance(mode, str):
            raise ContractError(ErrorCode.BAD_REQUEST, "mode must be a string")
        level = payload.get("level")
        if level is not None and (isinstance(level, bool) or not isinstance(level, int)):
            raise ContractError(ErrorCode.BAD_REQUEST, "level must be an integer")
        return handler.create(registry, mode, payload.get("seed"), level)
    if not rest:
        raise ContractError(ErrorCode.BAD_REQUEST, "missing session id")
    session_id = rest[0]
    action = rest[1] if len(rest) > 1 else None
    if method == "GET" and action == "state":
        return handler.state(registry, session_id)
    if method == "POST" and action == "commands":
        return handler.command(registry, session_id, body or {})
    raise ContractError(ErrorCode.BAD_REQUEST, f"unknown action: {method} {path}")


def make_direct(registry, api_mode: str):
    """Return a callable with the HTTP signature, for the in-process transport."""

    def call(method: str, path: str, body=None) -> dict:
        return dispatch(registry, api_mode, method, path, body)

    return call
