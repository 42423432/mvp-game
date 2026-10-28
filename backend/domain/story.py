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
    # Second batch: quirky trades, spread by min_floor. An event without min_floor is available
    # from floor 1; every option is paid up front by story.affordable, so prices stay honest.
    "vending_machine": {
        "name": "自动售货机",
        "text": "一台自动售货机卡在石缝里，灯还亮着。投币口旁边贴着手写纸条：「坏了，但你可以试试。」",
        "min_floor": 0,
        "options": [
            {
                "label": "投 15 金币，拍它两下",
                "detail": "掉出一张卡（按当前层解锁范围）",
                "cost_gold": 15,
                "effects": [{"op": OP_LOSE_GOLD, "value": 15}, {"op": OP_GRANT_CARD, "rarity": "common"}],
            },
            {
                "label": "踹它一脚",
                "detail": "失去 3 点生命，掉出 8 金币",
                "require_hp": 3,
                "effects": [{"op": OP_LOSE_HP, "value": 3}, {"op": OP_GAIN_GOLD, "value": 8}],
            },
            {"label": "算了", "detail": "+5 金币，转身离开", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "abyss_takeout": {
        "name": "深渊外卖",
        "text": "一份外卖放在门口，收据上写着「给下面那位」。包装还冒着热气，气味像某种深海的东西。",
        "min_floor": 1,
        "options": [
            {
                "label": "趁热吃",
                "detail": "回复 8 点生命，最大生命 -2（辣到灵魂缩水）",
                "effects": [{"op": OP_HEAL, "value": 8}, {"op": OP_LOSE_MAX_HP, "value": 2}],
            },
            {
                "label": "转手卖掉",
                "detail": "+20 金币",
                "effects": [{"op": OP_GAIN_GOLD, "value": 20}],
            },
            {"label": "原样放回去", "detail": "+5 金币", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "talking_frog": {
        "name": "会说话的青蛙",
        "text": "一只青蛙蹲在路中间，张口就是人话：「我能教你一手，但我收费。」",
        "min_floor": 1,
        "options": [
            {
                "label": "听它讲",
                "detail": "花 10 金币，随机升级一张牌",
                "cost_gold": 10,
                "effects": [{"op": OP_LOSE_GOLD, "value": 10}, {"op": OP_UPGRADE_RANDOM}],
            },
            {
                "label": "让它闭嘴",
                "detail": "失去 2 点生命，抠出 6 金币",
                "require_hp": 2,
                "effects": [{"op": OP_LOSE_HP, "value": 2}, {"op": OP_GAIN_GOLD, "value": 6}],
            },
            {"label": "绕过去", "detail": "+5 金币", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "interview": {
        "name": "面试官",
        "text": "戴面具的家伙拦住你：「我们在评估你的潜力，请展示牌组。」他手里的评估表只有一栏：「能不能打」。",
        "min_floor": 2,
        "options": [
            {
                "label": "展示牌组",
                "detail": "失去 6 点生命，获得一张稀有牌",
                "require_hp": 6,
                "effects": [{"op": OP_LOSE_HP, "value": 6}, {"op": OP_GRANT_CARD, "rarity": "rare"}],
            },
            {
                "label": "谦虚一点",
                "detail": "+30 金币（他给了你车马费）",
                "effects": [{"op": OP_GAIN_GOLD, "value": 30}],
            },
            {"label": "反问他会不会打", "detail": "+5 金币，他沉默了", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "wishing_well": {
        "name": "许愿池",
        "text": "池底的硬币比你见过的金币还多。水面倒映着你，也倒映着一些你没见过的东西。",
        "min_floor": 2,
        "options": [
            {
                "label": "投 25 金币许愿",
                "detail": "获得一件遗物",
                "cost_gold": 25,
                "effects": [{"op": OP_LOSE_GOLD, "value": 25}, {"op": OP_GRANT_RELIC}],
            },
            {
                "label": "把手伸进水里",
                "detail": "失去 5 点生命，捞到 15 金币",
                "require_hp": 5,
                "effects": [{"op": OP_LOSE_HP, "value": 5}, {"op": OP_GAIN_GOLD, "value": 15}],
            },
            {"label": "不投", "detail": "+5 金币", "effects": [{"op": OP_GAIN_GOLD, "value": 5}]},
        ],
    },
    "mirror_self": {
        "name": "镜子里的自己",
        "text": "水面倒映出的你比本人胖了一圈，还冲你挑了挑眉。",
        "min_floor": 3,
        "options": [
            {
                "label": "跟它打一架",
                "detail": "失去 12 点生命，获得一张稀有牌",
                "require_hp": 12,
                "effects": [{"op": OP_LOSE_HP, "value": 12}, {"op": OP_GRANT_CARD, "rarity": "rare"}],
            },
            {
                "label": "握手言和",
                "detail": "回复 10 点生命",
                "effects": [{"op": OP_HEAL, "value": 10}],
            },
            {
                "label": "砸了镜子",
                "detail": "最大生命 -6，捡到 20 金币",
                "effects": [{"op": OP_LOSE_MAX_HP, "value": 6}, {"op": OP_GAIN_GOLD, "value": 20}],
            },
        ],
    },
}

EVENT_IDS = tuple(EVENTS)



def pool_for_floor(floor: int) -> list:
    """Event ids allowed at this floor; never empty, so a roll can always resolve."""
    pool = [event_id for event_id, event in EVENTS.items() if int(event.get("min_floor", 0)) <= floor]
    return sorted(pool or list(EVENTS))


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
