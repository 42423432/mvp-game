"""Shape of the state DTO. The frontend renders nothing it cannot find here."""

API_VERSION_FIELD = "api_version"

SCREEN_COMBAT = "combat"
SCREEN_MAP = "map"
SCREEN_REWARD = "reward"
SCREEN_CAMPFIRE = "campfire"
SCREEN_TREASURE = "treasure"
SCREEN_SHOP = "shop"
SCREEN_RELIC_REWARD = "relic_reward"
SCREEN_EVENT = "event"
SCREEN_VICTORY = "victory"
SCREEN_DEFEAT = "defeat"

SCREENS = (
    SCREEN_COMBAT,
    SCREEN_MAP,
    SCREEN_REWARD,
    SCREEN_CAMPFIRE,
    SCREEN_TREASURE,
    SCREEN_SHOP,
    SCREEN_RELIC_REWARD,
    SCREEN_EVENT,
    SCREEN_VICTORY,
    SCREEN_DEFEAT,
)

REQUIRED_TOP = ("api_version", "session", "screen", "choices")
REQUIRED_SESSION = (
    "session_id", "mode", "seed", "floor", "floors_total",
    "hp", "max_hp", "gold", "relics", "potions", "deck_size",
)
REQUIRED_COMBAT = ("turn", "phase", "energy", "max_energy", "block", "statuses", "hp", "max_hp", "hand", "piles", "enemies", "events")
REQUIRED_ENEMY = ("id", "name", "hp", "max_hp", "block", "statuses", "intent")
REQUIRED_CARD = ("uid", "card_id", "name", "cost", "type", "upgraded", "desc", "playable")
REQUIRED_CHOICE = ("index", "kind", "label", "detail", "enabled")


def validate_state(state) -> list:
    """Shallow structural check used by contract tests and by the client on arrival."""
    problems = []
    if not isinstance(state, dict):
        return ["state is not an object"]
    for key in REQUIRED_TOP:
        if key not in state:
            problems.append(f"missing top-level key: {key}")
    session = state.get("session")
    if not isinstance(session, dict):
        problems.append("session is not an object")
    else:
        for key in REQUIRED_SESSION:
            if key not in session:
                problems.append(f"missing session key: {key}")
    screen = state.get("screen")
    if screen not in SCREENS:
        problems.append(f"unknown screen: {screen!r}")
    choices = state.get("choices")
    if not isinstance(choices, list):
        problems.append("choices is not a list")
    else:
        for choice in choices:
            if not isinstance(choice, dict):
                problems.append("choice is not an object")
                continue
            for key in REQUIRED_CHOICE:
                if key not in choice:
                    problems.append(f"missing choice key: {key}")
    if screen == SCREEN_COMBAT:
        combat = state.get("combat")
        if not isinstance(combat, dict):
            problems.append("combat screen without combat object")
        else:
            for key in REQUIRED_COMBAT:
                if key not in combat:
                    problems.append(f"missing combat key: {key}")
            for card in combat.get("hand") or []:
                if not isinstance(card, dict):
                    problems.append("hand item is not an object")
                    continue
                for key in REQUIRED_CARD:
                    if key not in card:
                        problems.append(f"missing hand card key: {key}")
            for enemy in combat.get("enemies") or []:
                if not isinstance(enemy, dict):
                    problems.append("enemy item is not an object")
                    continue
                for key in REQUIRED_ENEMY:
                    if key not in enemy:
                        problems.append(f"missing enemy key: {key}")
    if screen == SCREEN_EVENT:
        story = state.get("story")
        if not isinstance(story, dict) or not story.get("name") or not story.get("text"):
            problems.append("event screen requires story{name,text}")
    return problems
