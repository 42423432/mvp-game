"""The single place domain state becomes the contract DTO."""

from shared.contract.api_version import API_VERSION

from ..domain import cards as cardlib
from ..domain import combat as combatus
from ..domain import enemies as enemylib
from ..domain import mapgen
from ..domain import potions as potionlib
from ..domain import relics as reliclib
from ..domain import shop as shoplib
from ..domain import story as storylib
from ..domain.entities import POISON, STATUS_LABELS, VULNERABLE, WEAK, STRENGTH
from ..domain.enemies import intent_label
from shared.contract.dto import STAT_KEYS

MAX_EVENTS = 40


def _status_list(statuses: dict) -> list:
    return [
        {"key": key, "label": STATUS_LABELS.get(key, key), "amount": int(amount)}
        for key, amount in sorted(statuses.items())
        if amount
    ]


def _flavor(card_id: str) -> str:
    """One line of deadpan flavour text, or "" for cards that do not have one."""
    return str(cardlib.card_def(card_id).get("flavor", ""))


def _session_block(run) -> dict:
    return {
        "session_id": run.session_id,
        "mode": run.mode,
        "seed": run.seed,
        "floor": run.floor,
        "floors_total": run.floors_total,
        "hp": run.hp,
        "max_hp": run.max_hp,
        "gold": run.gold,
        "relics": [
            {"id": relic, "name": reliclib.relic_name(relic), "desc": reliclib.relic_desc(relic)}
            for relic in run.relics
        ],
        "potions": [
            {"index": index, "id": potion, "name": potionlib.name_of(potion), "desc": potionlib.desc_of(potion),
                "usable": run.combat is not None and run.combat.phase == "player",
            }
            for index, potion in enumerate(run.potions)
        ],
        "deck_size": len(run.deck),
        "deck": [
            {
                "uid": card.uid,
                "card_id": card.card_id,
                "name": cardlib.card_name(card.card_id),
                "upgraded": card.upgraded,
                "cost": cardlib.cost_of(card.card_id, card.upgraded),
                "type": cardlib.card_def(card.card_id)["type"],
                "desc": cardlib.describe(card.card_id, card.upgraded),
                "flavor": _flavor(card.card_id),
            }
            for card in run.deck
        ],
        "stats": {key: int(run.stats.get(key, 0)) for key in STAT_KEYS},
    }


def _pile_block(cards) -> list:
    """Contents of one pile, sorted so the draw order never leaks through the DTO."""
    entries = [
        {
            "uid": card.uid,
            "card_id": card.card_id,
            "name": cardlib.card_name(card.card_id),
            "cost": cardlib.cost_of(card.card_id, card.upgraded),
            "type": cardlib.card_def(card.card_id)["type"],
            "upgraded": card.upgraded,
            "desc": cardlib.describe(card.card_id, card.upgraded),
            "flavor": _flavor(card.card_id),
        }
        for card in cards
    ]
    return sorted(entries, key=lambda item: (item["cost"], item["name"], item["uid"]))


def _hand_block(run, combat) -> list:
    hand = []
    for card in combat.hand:
        cost = cardlib.cost_of(card.card_id, card.upgraded)
        effects = cardlib.effects_of(card.card_id, card.upgraded)
        targeted = any(
            effect["op"]
            in (
                cardlib.OP_DAMAGE,
                cardlib.OP_DAMAGE_MULTI,
                cardlib.OP_STATUS_ENEMY,
                cardlib.OP_POISON,
                cardlib.OP_DAMAGE_FROM_BLOCK,
            )
            for effect in effects
        )
        hand.append(
            {
                "uid": card.uid,
                "card_id": card.card_id,
                "name": cardlib.card_label(card),
                "cost": cost,
                "type": cardlib.card_def(card.card_id)["type"],
                "upgraded": card.upgraded,
                "desc": cardlib.describe(card.card_id, card.upgraded),
                "flavor": _flavor(card.card_id),
                "art": cardlib.card_def(card.card_id).get("art", ""),
                "playable": combat.phase == "player" and cost <= combat.player.energy,
                "targeted": targeted,
                "rarity": cardlib.card_def(card.card_id)["rarity"],
            }
        )
    return hand


def _combat_block(run, combat) -> dict:
    enemies = []
    for enemy in combat.enemies:
        intent = dict(enemy.intent or {})
        if enemy.alive and intent.get("kind") in (enemylib.ATTACK, enemylib.ATTACK_MULTI):
            hits = max(1, int(intent.get("hits", 1)))
            per_hit = combatus.expected_damage(intent.get("value", 0), enemy.statuses, combat.player.statuses)
            intent["label"] = f"攻击 {per_hit}" + (f"×{hits}" if hits > 1 else "")
            intent["expected_damage"] = per_hit * hits
        else:
            intent["label"] = intent_label(intent) if enemy.alive else ""
        enemies.append(
            {
                "id": enemy.eid,
                "name": enemy.name,
                "hp": enemy.hp,
                "max_hp": enemy.max_hp,
                "block": enemy.block,
                "statuses": _status_list(enemy.statuses),
                "alive": enemy.alive,
                "def_id": enemy.def_id,
                "intent": intent,
            }
        )
    return {
        "turn": combat.turn,
        "phase": combat.phase,
        "energy": combat.player.energy,
        "max_energy": combat.player.max_energy,
        "block": combat.player.block,
        "statuses": _status_list(combat.player.statuses),
        "hp": run.hp,
        "max_hp": run.max_hp,
        "hand": _hand_block(run, combat),
        "piles": {
            "draw": len(combat.draw),
            "discard": len(combat.discard),
            "exhaust": len(combat.exhaust),
        },
        "pile_cards": {
            "draw": _pile_block(combat.draw),
            "discard": _pile_block(combat.discard),
            "exhaust": _pile_block(combat.exhaust),
        },
        "enemies": enemies,
        "events": list(combat.events)[-MAX_EVENTS:],
    }


def _choice(index: int, kind: str, label: str, detail: str = "", enabled: bool = True, card=None) -> dict:
    choice = {"index": index, "kind": kind, "label": label, "detail": detail, "enabled": bool(enabled)}
    if card:
        choice["card"] = card
    return choice


def _card_payload(card_id: str, upgraded: bool = False) -> dict:
    definition = cardlib.card_def(card_id)
    return {
        "card_id": card_id,
        "name": cardlib.card_name(card_id),
        "cost": cardlib.cost_of(card_id, upgraded),
        "type": cardlib.TYPE_LABELS[definition["type"]],
        "rarity": definition["rarity"],
        "desc": cardlib.describe(card_id, upgraded),
        "flavor": definition.get("flavor", ""),
        "art": definition.get("art", ""),
        "upgraded": upgraded,
    }


def _choices(run) -> list:
    if run.screen == "event":
        event = storylib.EVENTS.get(run.pending.get("event_id") or "") or {"options": []}
        choices = []
        for index, option in enumerate(event.get("options") or []):
            choices.append(
                _choice(index, "story", option["label"], option["detail"], storylib.affordable(option, run))
            )
        return choices
    if run.screen == "map":
        nodes = run.pending.get("nodes") or []
        return [
            _choice(
                index,
                node["kind"],
                mapgen.KIND_LABELS[node["kind"]],
                mapgen.KIND_DETAILS[node["kind"]],
            )
            for index, node in enumerate(nodes)
        ]
    if run.screen == "reward":
        cards = run.pending.get("reward_cards") or []
        choices = [
            _choice(
                index,
                "card",
                cardlib.card_name(card_id),
                f"{cardlib.RARITY_LABELS[cardlib.card_def(card_id)['rarity']]} · "
                f"费用 {cardlib.cost_of(card_id, False)} · {cardlib.TYPE_LABELS[cardlib.card_def(card_id)['type']]} · "
                + cardlib.describe(card_id, False),
                card=_card_payload(card_id),
            )
            for index, card_id in enumerate(cards)
        ]
        choices.append(_choice(len(cards), "skip", "跳过", "不拿牌，直接前往下一层"))
        return choices
    if run.screen == "campfire":
        stage = run.pending.get("campfire_stage", "menu")
        if stage == "menu":
            return [
                _choice(0, "rest", "休息", f"回复 {int(run.max_hp * 0.3)} 点生命"),
                _choice(1, "upgrade", "锻造", "升级牌组中的一张牌"),
            ]
        upgradable = [card for card in run.deck if not card.upgraded]
        return [
            _choice(
                index,
                "upgrade_card",
                cardlib.card_name(card.card_id),
                cardlib.describe(card.card_id, True),
                card=_card_payload(card.card_id, upgraded=True),
            )
            for index, card in enumerate(upgradable)
        ]
    if run.screen == "relic_reward":
        options = run.pending.get("relic_choices") or []
        choices = [
            _choice(index, "relic", reliclib.relic_name(relic), reliclib.relic_desc(relic))
            for index, relic in enumerate(options)
        ]
        choices.append(_choice(len(options), "skip", "跳过", "不拿遗物，继续选牌"))
        return choices
    if run.screen == "shop":
        items = shoplib.offers(run.pending.get("shop") or {}, run.gold, run.deck, run.potions)
        return [
            _choice(
                index,
                item["slot"],
                item["label"],
                item["detail"],
                item["enabled"],
                card=_card_payload(item["card"]) if item.get("card") else None,
            )
            for index, item in enumerate(items)
        ]
    if run.screen == "treasure":
        return [_choice(0, "continue", "继续", "前往下一层")]
    if run.screen in ("victory", "defeat"):
        return [_choice(0, "restart", "再来一局", "用同一模式重新开始")]
    return []


def project(run) -> dict:
    state = {
        "api_version": API_VERSION,
        "session": _session_block(run),
        "screen": run.screen,
        "choices": _choices(run),
        "combat": None,
        "events": list(run.events)[-MAX_EVENTS:],
        "outcome": run.outcome,
    }
    if run.screen == "combat" and run.combat is not None:
        state["combat"] = _combat_block(run, run.combat)
    if run.screen == "event":
        event_id = run.pending.get("event_id") or ""
        state["story"] = (
            {"name": storylib.name_of(event_id), "text": storylib.text_of(event_id)} if event_id else None
        )
    return state
