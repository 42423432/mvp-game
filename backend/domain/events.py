"""Structured events. The backend never formats prose; the presenter does."""

COMBAT_START = "combat_start"
COMBAT_WON = "combat_won"
DEFEAT = "defeat"
TURN_START = "turn_start"
ENEMY_TURN = "enemy_turn"
CARD_PLAYED = "card_played"
DAMAGE = "damage"
BLOCK = "block"
BLOCK_GAIN = "block_gain"
STATUS = "status"
POISON = "poison"
HEAL = "heal"
DRAW = "draw"
ENERGY = "energy"
ENEMY_DIED = "enemy_died"
INTENT = "intent"
INVALID = "invalid"
REWARD = "reward"
RELIC = "relic"
NODE_CHOSEN = "node_chosen"
FLOOR_ADVANCE = "floor_advance"
GOLD = "gold"
UPGRADE = "upgrade"
MAX_HP = "max_hp"
CARD_ADDED = "card_added"

MAX_EVENTS = 60


def ev(kind: str, **payload) -> dict:
    payload["kind"] = kind
    return payload


def invalid(reason: str, code: str = "ILLEGAL_MOVE") -> dict:
    return ev(INVALID, reason=reason, code=code)


def trim(events: list) -> list:
    return events[-MAX_EVENTS:]
