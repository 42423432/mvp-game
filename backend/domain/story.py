"""Event-node content: story choices with real costs.

Pure data. Effects are plain dicts that game_state interprets, so adding an event never touches
the rules engine. Costs are *requirements* too: an option whose price you cannot pay is disabled
both in the projection and in the command handler, so nothing is ever discounted.
"""

OP_LOSE_HP = "lose_hp"
OP_LOSE_MAX_HP = "lose_max_hp"
OP_GAIN_GOLD = "gain_gold"
OP_LOSE_GOLD = "lose_gold"
OP_HEAL = "heal"
OP_GRANT_CARD = "grant_card"
OP_GRANT_RELIC = "grant_relic"
OP_UPGRADE_RANDOM = "upgrade_random"

EVENTS = {
    "altar": {
        "name": "神秘祭坛",
        "text": "石台上刻着看不懂的咒文，凹槽里还有干涸的血迹。它似乎在等一个代价。",
        "options": [
            {
                "label": "献祭 8 点生命",
                "detail": "祭坛回赠一张强力卡（按当前层解锁范围）",
                "require_hp": 8,
                "effects": [{"op": OP_LOSE_HP, "value": 8}, {"op": OP_GRANT_CARD, "rarity": "rare"}],
            },
            {"label": "收起供品离开", "detail": "+5 金币，不冒险", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "caravan": {
        "name": "商队遗骸",
        "text": "翻倒的货车压在沙里，货物大半已经烂掉，但账本还完整。",
        "options": [
            {
                "label": "买下幸存货物（40 金币）",
                "detail": "换得一件遗物",
                "cost_gold": 40,
                "require_relic": True,
                "effects": [{"op": OP_LOSE_GOLD, "value": 40}, {"op": OP_GRANT_RELIC}],
            },
            {
                "label": "搜刮散落金币",
                "detail": "获得 25 金币",
                "effects": [{"op": OP_GAIN_GOLD, "value": 25}],
            },
        ],
    },
    "ascetic": {
        "name": "苦修者",
        "text": "他在石缝里打坐，说愿意用自己的方式帮你变强，但你得先交出一点东西。",
        "options": [
            {
                "label": "接受苦修",
                "detail": "最大生命 -12，回复 15 点生命，随机升级一张牌",
                "effects": [
                    {"op": OP_LOSE_MAX_HP, "value": 12},
                    {"op": OP_HEAL, "value": 15},
                    {"op": OP_UPGRADE_RANDOM},
                ],
            },
            {"label": "谢绝", "detail": "+5 金币，保持现状", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "bog": {
        "name": "毒沼",
        "text": "雾气贴着水面走。对岸闪着金光，但这条路不好走。",
        "options": [
            {
                "label": "涉水而过",
                "detail": "失去 5 点生命，获得 18 金币",
                "require_hp": 5,
                "effects": [{"op": OP_LOSE_HP, "value": 5}, {"op": OP_GAIN_GOLD, "value": 18}],
            },
            {"label": "绕路", "detail": "+5 金币，安全绕行", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
}

EVENT_IDS = tuple(EVENTS)


def get(event_id: str) -> dict:
    return EVENTS[event_id]


def name_of(event_id: str) -> str:
    return EVENTS.get(event_id, {"name": event_id})["name"]


def text_of(event_id: str) -> str:
    return EVENTS.get(event_id, {"text": ""})["text"]


def affordable(option: dict, run) -> bool:
    """True when the player can actually pay this option's price."""
    from . import relics as reliclib

    if int(option.get("cost_gold") or 0) > run.gold:
        return False
    if int(option.get("require_hp") or 0) and run.hp <= int(option["require_hp"]):
        return False
    if option.get("require_relic") and not [r for r in reliclib.RELIC_POOL if r not in run.relics]:
        return False
    return True
