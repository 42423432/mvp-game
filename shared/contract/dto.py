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

# Additive fields: a client that predates them may not see them, but when the server sends
# them they must be complete. That keeps "deck shows costs" and "piles are browsable" honest.
DECK_CARD_KEYS = ("uid", "card_id", "name", "upgraded", "cost", "type", "desc")
STAT_KEYS = ("turns_played", "cards_played", "damage_dealt", "damage_taken", "elites_killed", "potions_used", "gold_earned")
PILE_NAMES = ("draw", "discard", "exhaust")


def _card_required_keys(cards) -> tuple:
    """Additive card fields must not break a server that predates them.

    `deck` existed before cost/type/desc, so an entry without them means the server speaks the
    older shape and only the original keys are enforced. Pile entries only exist at all on
    servers that already send the richer shape.
    """
    first = cards[0] if cards else None
    if isinstance(first, dict) and "cost" in first and "type" in first and "desc" in first:
        return DECK_CARD_KEYS
    if first is None:
        return DECK_CARD_KEYS
    return ("uid", "card_id", "name", "upgraded")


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
        deck = session.get("deck")
        if deck is not None:
            if not isinstance(deck, list):
                problems.append("session.deck is not a list")
            else:
                deck_keys = _card_required_keys(deck)
                for card in deck:
                    if not isinstance(card, dict):
                        problems.append("deck item is not an object")
                        continue
                    for key in deck_keys:
                        if key not in card:
                            problems.append(f"missing deck card key: {key}")
        stats = session.get("stats")
        if stats is not None:
            if not isinstance(stats, dict):
                problems.append("session.stats is not an object")
            else:
                for key in STAT_KEYS:
                    if key not in stats:
                        problems.append(f"missing stat: {key}")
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
            pile_cards = combat.get("pile_cards")
            if pile_cards is not None:
                if not isinstance(pile_cards, dict):
                    problems.append("combat.pile_cards is not an object")
                else:
                    for name in PILE_NAMES:
                        cards = pile_cards.get(name)
                        if not isinstance(cards, list):
                            problems.append(f"pile_cards.{name} is not a list")
                            continue
                        pile_keys = _card_required_keys(cards)
                        for card in cards:
                            if not isinstance(card, dict):
                                problems.append(f"pile_cards.{name} item is not an object")
                                continue
                            for key in pile_keys:
                                if key not in card:
                                    problems.append(f"missing pile card key: {key}")
    if screen == SCREEN_EVENT:
        story = state.get("story")
        if not isinstance(story, dict) or not story.get("name") or not story.get("text"):
            problems.append("event screen requires story{name,text}")
    return problems
