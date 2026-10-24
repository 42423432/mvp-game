"""Potions: one-shot consumables used during combat.

Content plus a single applier. Potions are the "I need an answer right now" layer: they do not
scale with the deck, so they stay a limited resource (3 slots, bought or dropped).
"""

from . import combat as combatus
from .entities import bump
from .events import COMBAT_WON, DEFEAT, STATUS, ev

MAX_SLOTS = 3
SHOP_PRICE = 50

POTION_DEFS = {
    "heal": {"name": "治疗药水", "desc": "回复 20 点生命", "effect": {"op": "heal", "value": 20}},
    "strength": {
        "name": "力量药水",
        "desc": "本场战斗获得 2 层力量",
        "effect": {"op": "status_self", "status": "strength", "value": 2},
    },
    "fire": {"name": "火焰药水", "desc": "对目标造成 15 点伤害", "effect": {"op": "damage", "value": 15}},
    "guard": {"name": "铁壁药水", "desc": "获得 12 点格挡", "effect": {"op": "block", "value": 12}},
}

POTION_IDS = tuple(sorted(POTION_DEFS))


def name_of(potion_id: str) -> str:
    return POTION_DEFS.get(potion_id, {"name": potion_id})["name"]


def desc_of(potion_id: str) -> str:
    return POTION_DEFS.get(potion_id, {"desc": ""})["desc"]


def random_id(rng, salt: str = "potion") -> str:
    return rng.choice(POTION_IDS, salt)


def apply(run, potion_id: str, target_id, events: list) -> None:
    """Consume the potion's effect inside the current combat."""
    definition = POTION_DEFS.get(potion_id)
    if definition is None or run.combat is None:
        return
    combat = run.combat
    effect = definition["effect"]
    op = effect["op"]
    if op == "heal":
        combatus.heal(run, effect["value"], events)
    elif op == "block":
        combatus.gain_block(run, effect["value"], events)
    elif op == "status_self":
        bump(combat.player.statuses, effect["status"], effect["value"])
        events.append(ev(STATUS, target="player", status=effect["status"], amount=int(effect["value"])))
    elif op == "damage":
        enemy = combat.find_enemy(str(target_id)) if target_id else None
        if enemy is None or not enemy.alive:
            alive = combat.alive_enemies()
            enemy = alive[0] if alive else None
        if enemy is not None:
            combatus.damage_enemy(run, enemy, effect["value"], events)
    if run.hp <= 0:
        combat.phase = "lost"
        events.append(ev(DEFEAT))
    elif not combat.alive_enemies():
        combat.phase = "won"
        events.append(ev(COMBAT_WON))
