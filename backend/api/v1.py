"""Transport-agnostic v1 handlers: (registry in, plain dict out)."""

from shared.contract.api_version import API_VERSION
from shared.contract.errors import ContractError, ErrorCode

from ..domain import modes


def health(registry) -> dict:
    return {
        "api_version": API_VERSION,
        "modes": modes.names(),
        "store": getattr(registry.store, "name", "none"),
        "sessions": len(registry.sessions),
    }


def create(registry, mode=None, seed=None, level=None) -> dict:
    session = registry.create(mode or modes.DEFAULT_MODE, seed, level if level is not None else 1)
    return {"api_version": API_VERSION, "session_id": session.session_id, "state": session.state()}


def state(registry, session_id: str) -> dict:
    return {"api_version": API_VERSION, "state": registry.get(session_id).state()}


def command(registry, session_id: str, command: dict) -> dict:
    result = registry.apply(session_id, command)
    return {"api_version": API_VERSION, "events": result["events"], "state": result["state"]}
