"""Relic content and the combat hooks they own."""

BURNING_BLOOD = "burning_blood"
ANCHOR = "anchor"
LANTERN = "lantern"
THORN_PIN = "thorn_pin"
BANDAGE = "bandage"
IRON_BOOTS = "iron_boots"
VENOM_SAC = "venom_sac"
LEATHER_ARMOR = "leather_armor"
GREEDY_JAR = "greedy_jar"
HERB_POUCH = "herb_pouch"

RELIC_DEFS = {
    BURNING_BLOOD: {"name": "燃烧之血", "desc": "每场战斗胜利后回复 6 点生命"},
    ANCHOR: {"name": "铁锚", "desc": "战斗开始时获得 10 点格挡"},
    LANTERN: {"name": "提灯", "desc": "每场战斗第 1 回合额外获得 1 点能量"},
    THORN_PIN: {"name": "棘刺别针", "desc": "战斗开始时给所有敌人施加 1 层易伤"},
    BANDAGE: {"name": "坚韧绷带", "desc": "每回合开始获得 3 点格挡"},
    IRON_BOOTS: {"name": "铁靴", "desc": "战斗开始时获得 3 层力量"},
    VENOM_SAC: {"name": "毒囊", "desc": "战斗开始时给所有敌人 2 层中毒"},
    LEATHER_ARMOR: {"name": "皮甲", "desc": "获得时最大生命 +10 并回复 10 点生命"},
    GREEDY_JAR: {"name": "贪婪之壶", "desc": "每场战斗胜利额外获得 10 金币"},
    HERB_POUCH: {"name": "止血草", "desc": "每回合开始回复 2 点生命"},
}

STARTER_RELIC = BURNING_BLOOD
RELIC_POOL = (ANCHOR, LANTERN, THORN_PIN, BANDAGE, IRON_BOOTS, VENOM_SAC, LEATHER_ARMOR, GREEDY_JAR, HERB_POUCH)


def relic_name(relic_id: str) -> str:
    return RELIC_DEFS.get(relic_id, {"name": relic_id})["name"]


def relic_desc(relic_id: str) -> str:
    return RELIC_DEFS.get(relic_id, {"desc": ""})["desc"]
