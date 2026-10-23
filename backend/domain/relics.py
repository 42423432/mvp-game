"""Relic content and the combat hooks they own."""

BURNING_BLOOD = "burning_blood"
ANCHOR = "anchor"
LANTERN = "lantern"
THORN_PIN = "thorn_pin"
BANDAGE = "bandage"

RELIC_DEFS = {
    BURNING_BLOOD: {"name": "燃烧之血", "desc": "每场战斗胜利后回复 6 点生命"},
    ANCHOR: {"name": "铁锚", "desc": "战斗开始时获得 10 点格挡"},
    LANTERN: {"name": "提灯", "desc": "每场战斗第 1 回合额外获得 1 点能量"},
    THORN_PIN: {"name": "棘刺别针", "desc": "战斗开始时给所有敌人施加 1 层易伤"},
    BANDAGE: {"name": "坚韧绷带", "desc": "每回合开始获得 3 点格挡"},
}

STARTER_RELIC = BURNING_BLOOD
RELIC_POOL = (ANCHOR, LANTERN, THORN_PIN, BANDAGE)


def relic_name(relic_id: str) -> str:
    return RELIC_DEFS.get(relic_id, {"name": relic_id})["name"]


def relic_desc(relic_id: str) -> str:
    return RELIC_DEFS.get(relic_id, {"desc": ""})["desc"]
