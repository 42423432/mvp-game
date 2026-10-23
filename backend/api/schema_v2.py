"""v2 renames fields and wraps state, which is exactly the kind of change v1 clients must survive."""

RENAMES = {"hp": "health", "max_hp": "health_max", "deck_size": "deck_count"}
BACK = {value: key for key, value in RENAMES.items()}


def _rename(entity: dict, table: dict) -> dict:
    if not isinstance(entity, dict):
        return entity
    return {table.get(key, key): value for key, value in entity.items()}


def to_v2_state(state: dict) -> dict:
    out = dict(state)
    out["api_version"] = 2
    out["session"] = _rename(state.get("session") or {}, RENAMES)
    combat = state.get("combat")
    if isinstance(combat, dict):
        combat = _rename(combat, RENAMES)
        combat["enemies"] = [_rename(enemy, RENAMES) for enemy in combat.get("enemies") or []]
        out["combat"] = combat
    return out


def from_v2_state(state: dict) -> dict:
    out = dict(state)
    out["api_version"] = 1
    out["session"] = _rename(state.get("session") or {}, BACK)
    combat = state.get("combat")
    if isinstance(combat, dict):
        combat = _rename(combat, BACK)
        combat["enemies"] = [_rename(enemy, BACK) for enemy in combat.get("enemies") or []]
        out["combat"] = combat
    return out
