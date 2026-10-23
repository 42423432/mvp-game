"""Enemy content: hp ranges and turn patterns (one action per turn keeps intent display honest)."""

ATTACK = "attack"
ATTACK_MULTI = "attack_multi"
BLOCK = "block"
DEBUFF = "debuff"
BUFF = "buff"

TIER_NORMAL = "normal"
TIER_ELITE = "elite"
TIER_BOSS = "boss"

ENEMY_DEFS = {
    "slime": {
        "name": "史莱姆", "tier": TIER_NORMAL, "hp": (14, 18),
        "patterns": [
            {"kind": ATTACK, "value": 6},
            {"kind": BLOCK, "value": 5},
            {"kind": ATTACK, "value": 7},
        ],
    },
    "thug": {
        "name": "暴徒", "tier": TIER_NORMAL, "hp": (20, 24),
        "patterns": [
            {"kind": ATTACK, "value": 8},
            {"kind": DEBUFF, "status": "weak", "value": 1},
        ],
    },
    "archer": {
        "name": "弓手", "tier": TIER_NORMAL, "hp": (15, 19),
        "patterns": [
            {"kind": ATTACK_MULTI, "value": 5, "hits": 2},
            {"kind": BUFF, "value": 2},
        ],
    },
    "spider": {
        "name": "毒蛛", "tier": TIER_NORMAL, "hp": (11, 15),
        "patterns": [
            {"kind": DEBUFF, "status": "poison", "value": 3},
            {"kind": ATTACK, "value": 6},
        ],
    },
    "golem": {
        "name": "泥偶", "tier": TIER_NORMAL, "hp": (27, 32),
        "patterns": [
            {"kind": BLOCK, "value": 8},
            {"kind": ATTACK, "value": 11},
            {"kind": ATTACK, "value": 14},
        ],
    },
    "shaman": {
        "name": "萨满", "tier": TIER_NORMAL, "hp": (17, 21),
        "patterns": [
            {"kind": DEBUFF, "status": "vulnerable", "value": 2},
            {"kind": ATTACK, "value": 7},
        ],
    },
    "warden": {
        "name": "精英守卫", "tier": TIER_ELITE, "hp": (46, 52),
        "patterns": [
            {"kind": ATTACK_MULTI, "value": 8, "hits": 2},
            {"kind": BLOCK, "value": 12},
            {"kind": ATTACK, "value": 20},
        ],
    },
    "depth_lord": {
        "name": "深渊之主", "tier": TIER_BOSS, "hp": (100, 100),
        "patterns": [
            {"kind": ATTACK, "value": 13},
            {"kind": DEBUFF, "status": "vulnerable", "value": 2},
            {"kind": BLOCK, "value": 15},
            {"kind": ATTACK, "value": 26},
        ],
    },
}

NORMAL_POOL = ("slime", "thug", "archer", "spider", "golem", "shaman")
ELITE_POOL = ("warden",)
BOSS_POOL = ("depth_lord",)

INTENT_LABELS = {
    ATTACK: "攻击 {value}",
    ATTACK_MULTI: "攻击 {value}×{hits}",
    BLOCK: "防御 {value}",
    DEBUFF: "削弱",
    BUFF: "强化",
}


def intent_label(intent: dict) -> str:
    kind = (intent or {}).get("kind", ATTACK)
    template = INTENT_LABELS.get(kind, "未知")
    try:
        return template.format(**intent)
    except KeyError:
        return template
