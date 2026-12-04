"""v2 handlers: renamed state fields, an explicit revision, and batched commands."""

from shared.contract.errors import ContractError, ErrorCode

from ..domain import modes
from .schema_v2 import to_v2_state

VERSION = 2


def health(registry) -> dict:
    return {
        "api_version": VERSION,
        "modes": modes.names(),
        "store": getattr(registry.store, "name", "none"),
        "sessions": len(registry.sessions),
    }


def create(registry, mode=None, seed=None, level=None) -> dict:
    session = registry.create(mode or modes.DEFAULT_MODE, seed, level if level is not None else 1)
    return {
        "api_version": VERSION,
        "rev": registry.rev(session.session_id),
        "session_id": session.session_id,
        "state": to_v2_state(session.state()),
    }


def state(registry, session_id: str) -> dict:
    session = registry.get(session_id)
    return {"api_version": VERSION, "rev": registry.rev(session_id), "state": to_v2_state(session.state())}


def _batch(body) -> list:
    if isinstance(body, dict) and isinstance(body.get("commands"), list):
        return body["commands"]
    if isinstance(body, dict) and body.get("type"):
        return [body]
    raise ContractError(ErrorCode.BAD_REQUEST, "v2 expects {commands: [...]}")


def command(registry, session_id: str, body) -> dict:
    commands = _batch(body)
    if not commands:
        raise ContractError(ErrorCode.BAD_REQUEST, "commands must not be empty")
    events = []
    state = None
    for item in commands:
        result = registry.apply(session_id, item)
        events.extend(result["events"])
        state = result["state"]
    return {
        "api_version": VERSION,
        "rev": registry.rev(session_id),
        "events": events,
        "state": to_v2_state(state),
    }
