"""Deterministic map generation: what the player may choose on each floor."""

from . import enemies as enemylib
from . import modes as modelib

BATTLE = "battle"
ELITE = "elite"
CAMPFIRE = "campfire"
TREASURE = "treasure"
SHOP = "shop"
EVENT = "event"
BOSS = "boss"

KIND_LABELS = {BATTLE: "战斗", ELITE: "精英", CAMPFIRE: "篝火", TREASURE: "宝藏", SHOP: "商店", EVENT: "遭遇", BOSS: "Boss"}
KIND_DETAILS = {
    BATTLE: "普通战斗，胜利后获得新卡",
    ELITE: "精英战斗，胜利后可选一件遗物",
    CAMPFIRE: "休息回复生命，或锻造升级一张卡",
    TREASURE: "打开宝箱，获得遗物",
    SHOP: "花金币买卡、买遗物，或删掉一张弱牌",
    EVENT: "一个需要抉择的遭遇，有代价也有回报",
    BOSS: "本层首领，胜利即通关",
}

WEIGHTS = ((BATTLE, 0.43), (ELITE, 0.13), (CAMPFIRE, 0.13), (TREASURE, 0.09), (SHOP, 0.12), (EVENT, 0.10))


def _roll_kind(run, floor: int) -> str:
    roll = run.rng.randint(1, 100, "node_kind")
    cursor = 0
    for kind, weight in WEIGHTS:
        cursor += int(weight * 100)
        if roll <= cursor:
            return kind
    return BATTLE


def node_choices(run, floor: int, count: int) -> list:
    config = modelib.config_for(run.mode)
    is_boss = (floor % config.boss_every == 0) if config.endless else (floor in config.boss_floors)
    if is_boss:
        return [{"id": f"f{floor}-0", "kind": BOSS, "floor": floor}]
    if floor in config.elite_floors:
        return [{"id": f"f{floor}-0", "kind": ELITE, "floor": floor}]
    nodes = []
    seen = set()
    for index in range(max(1, count)):
        kind = _roll_kind(run, floor)
        # Two identical kinds turn "choose your path" into a coin flip, so reroll a bounded
        # number of times. If every kind is taken, accept the duplicate instead of looping.
        for _ in range(len(WEIGHTS)):
            if kind not in seen:
                break
            kind = _roll_kind(run, floor)
        seen.add(kind)
        nodes.append({"id": f"f{floor}-{index}", "kind": kind, "floor": floor})
    return nodes


def encounter_for(run, kind: str, floor: int) -> list:
    if kind == BOSS:
        return [run.rng.choice(list(enemylib.BOSS_POOL), "boss")]
    if kind == ELITE:
        return [run.rng.choice(list(enemylib.ELITE_POOL), "elite")]
    count = 1 if floor <= 1 else (3 if floor >= 4 else 2)
    pool = [def_id for def_id in enemylib.NORMAL_POOL]
    picked = run.rng.sample(pool, min(count, len(pool)), "encounter")
    return picked or [pool[0]]
