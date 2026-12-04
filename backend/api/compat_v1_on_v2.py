"""Serve the v1 contract on top of the v2 implementation.

This is the "backend changed, frontend untouched" path: the frontend keeps speaking v1.
"""

from shared.contract.api_version import API_VERSION
from shared.contract.errors import ContractError, ErrorCode

from . import v2
from .schema_v2 import from_v2_state


def _to_v1(response: dict) -> dict:
    out = {"api_version": API_VERSION}
    if "session_id" in response:
        out["session_id"] = response["session_id"]
    if "events" in response:
        out["events"] = response["events"]
    if "state" in response:
        out["state"] = from_v2_state(response["state"])
    return out


def health(registry) -> dict:
    upstream = v2.health(registry)
    return {
        "api_version": API_VERSION,
        "modes": upstream["modes"],
        "store": upstream["store"],
        "sessions": upstream["sessions"],
        "compat": "v1-on-v2",
    }


def create(registry, mode=None, seed=None, level=None) -> dict:
    return _to_v1(v2.create(registry, mode, seed, level))


def state(registry, session_id: str) -> dict:
    return _to_v1(v2.state(registry, session_id))


def command(registry, session_id: str, body) -> dict:
    if isinstance(body, dict) and isinstance(body.get("commands"), list) and len(body["commands"]) > 1:
        raise ContractError(ErrorCode.BAD_REQUEST, "v1 accepts a single command per request")
    return _to_v1(v2.command(registry, session_id, body))
