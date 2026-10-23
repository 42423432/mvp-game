"""Let a v1 frontend talk to a v2 backend.

Everything the shape change costs the frontend lives in this file; presenter and views stay untouched.
"""

from shared.contract import codec, dto
from shared.contract.api_version import API_VERSION
from shared.contract.errors import ContractError, ErrorCode

BACK = {"health": "hp", "health_max": "max_hp", "deck_count": "deck_size"}


def _rename(entity, table) -> dict:
    if not isinstance(entity, dict):
        return entity
    return {table.get(key, key): value for key, value in entity.items()}


def state_from_v2(state: dict) -> dict:
    out = dict(state)
    out["api_version"] = API_VERSION
    out["session"] = _rename(state.get("session") or {}, BACK)
    combat = state.get("combat")
    if isinstance(combat, dict):
        combat = _rename(combat, BACK)
        combat["enemies"] = [_rename(enemy, BACK) for enemy in combat.get("enemies") or []]
        out["combat"] = combat
    problems = dto.validate_state(out)
    if problems:
        raise ContractError(ErrorCode.BAD_REQUEST, "v2 state cannot be adapted: " + "; ".join(problems[:3]))
    return out


class V2Adapter:
    """Wraps a v2-speaking transport and exposes the v1 port."""

    def __init__(self, inner):
        self.inner = inner
        self.name = f"v2-adapter({inner.name})"

    def ping(self) -> dict:
        health = dict(self.inner.ping())
        health["api_version"] = API_VERSION
        health["backend_api_version"] = 2
        return health

    def new_session(self, mode=None, seed=None) -> dict:
        response = self.inner.new_session(mode, seed)
        return {
            "api_version": API_VERSION,
            "session_id": response["session_id"],
            "state": state_from_v2(response["state"]),
        }

    def state(self, session_id: str) -> dict:
        response = self.inner.state(session_id)
        return {"api_version": API_VERSION, "state": state_from_v2(response["state"])}

    def command(self, session_id: str, command: dict) -> dict:
        response = self.inner.command(session_id, command)
        return {
            "api_version": API_VERSION,
            "events": response.get("events") or [],
            "state": state_from_v2(response["state"]),
        }
