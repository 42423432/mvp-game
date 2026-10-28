"""Enemy content: hp ranges and turn patterns (one action per turn keeps intent display honest)."""

ATTACK = "attack"
ATTACK_MULTI = "attack_multi"
BLOCK = "block"
DEBUFF = "debuff"
BUFF = "buff"
COMPOSITE = "composite"
HEAL = "heal"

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
    "gladiator": {
        "name": "角斗士", "tier": TIER_NORMAL, "hp": (24, 29),
        "patterns": [
            {"kind": ATTACK, "value": 10},
            {"kind": DEBUFF, "status": "vulnerable", "value": 1},
            {"kind": ATTACK, "value": 12},
        ],
    },
    "toad": {
        "name": "毒蛙", "tier": TIER_NORMAL, "hp": (15, 19),
        "patterns": [
            {"kind": DEBUFF, "status": "poison", "value": 3},
            {"kind": ATTACK_MULTI, "value": 3, "hits": 2},
        ],
    },
    "hound": {
        "name": "双头犬", "tier": TIER_ELITE, "hp": (48, 54),
        "patterns": [
            {"kind": ATTACK_MULTI, "value": 6, "hits": 3},
            {"kind": BUFF, "value": 2},
            {"kind": ATTACK, "value": 16},
        ],
    },
    "depth_lord": {
        # 深渊之主：越打越凶。易伤+格挡同回合、力量+重击同回合，逼玩家在「攒伤害」和「留格挡」之间选。
        "name": "深渊之主", "tier": TIER_BOSS, "hp": (62, 62),
        "patterns": [
            {"kind": ATTACK, "value": 13},
            {"kind": ATTACK, "value": 18},
            {"kind": COMPOSITE, "actions": [{"kind": DEBUFF, "status": "vulnerable", "value": 2}, {"kind": BLOCK, "value": 15}]},
            {"kind": COMPOSITE, "actions": [{"kind": BUFF, "value": 1}, {"kind": ATTACK, "value": 10}]},
        ],
    },
    "corrupted_bishop": {
        # 腐化主教：自愈+爆发。强化与自愈同回合、虚弱与攻击同回合、双击与护甲同回合，拖久了会被回血拖死。
        "name": "腐化主教", "tier": TIER_BOSS, "hp": (70, 76),
        "patterns": [
            {"kind": ATTACK, "value": 10},
            {"kind": COMPOSITE, "actions": [{"kind": BUFF, "value": 3}, {"kind": HEAL, "value": 8}]},
            {"kind": COMPOSITE, "actions": [{"kind": DEBUFF, "status": "weak", "value": 2}, {"kind": ATTACK, "value": 9}]},
            {"kind": COMPOSITE, "actions": [{"kind": ATTACK_MULTI, "value": 9, "hits": 2}, {"kind": BLOCK, "value": 10}]},
        ],
    },
    "capybara": {
        # 卡皮巴拉：泡在温泉里，越打越困。防御+自愈、强化+防御循环，偶尔突然暴躁重击，甩水附带虚弱。
        "name": "卡皮巴拉", "tier": TIER_BOSS, "hp": (64, 70),
        "patterns": [
            {"kind": COMPOSITE, "actions": [{"kind": BLOCK, "value": 12}, {"kind": HEAL, "value": 5}]},
            {"kind": COMPOSITE, "actions": [{"kind": BUFF, "value": 2}, {"kind": BLOCK, "value": 8}]},
            {"kind": ATTACK, "value": 17},
            {"kind": COMPOSITE, "actions": [{"kind": ATTACK, "value": 8}, {"kind": DEBUFF, "status": "weak", "value": 2}]},
        ],
    },
    "hachimi": {
        # 哈基米（鬼畜区常驻嘉宾）：循环与洗脑。强化+格挡、自愈+格挡、双押攻击+虚弱、单曲循环重击。
        "name": "哈基米", "tier": TIER_BOSS, "hp": (60, 66),
        "patterns": [
            {"kind": COMPOSITE, "actions": [{"kind": BUFF, "value": 2}, {"kind": BLOCK, "value": 8}]},
            {"kind": COMPOSITE, "actions": [{"kind": HEAL, "value": 6}, {"kind": BLOCK, "value": 6}]},
            {"kind": COMPOSITE, "actions": [{"kind": ATTACK_MULTI, "value": 7, "hits": 2}, {"kind": DEBUFF, "status": "weak", "value": 1}]},
            {"kind": ATTACK, "value": 18},
        ],
    },
}

NORMAL_POOL = ("slime", "thug", "archer", "spider", "golem", "shaman", "gladiator", "toad")
ELITE_POOL = ("warden", "hound")
BOSS_POOL = ("depth_lord", "corrupted_bishop", "capybara", "hachimi")

INTENT_LABELS = {
    ATTACK: "攻击 {value}",
    ATTACK_MULTI: "攻击 {value}×{hits}",
    BLOCK: "防御 {value}",
    DEBUFF: "削弱",
    BUFF: "强化",
    HEAL: "自愈 {value}",
}


def intent_label(intent: dict) -> str:
    intent = intent or {}
    kind = intent.get("kind", ATTACK)
    if kind == COMPOSITE:
        parts = [intent_label(action) for action in intent.get("actions") or []]
        return " + ".join(part for part in parts if part)
    template = INTENT_LABELS.get(kind, "未知")
    try:
        return template.format(**intent)
    except KeyError:
        return template
