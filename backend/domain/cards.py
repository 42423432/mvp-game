"""Card content: definitions plus the text the presenter shows."""

from .entities import POISON, STRENGTH, VULNERABLE, WEAK, CardInstance

STARTER = "starter"
COMMON = "common"
UNCOMMON = "uncommon"
RARE = "rare"
RARITY_ORDER = (STARTER, COMMON, UNCOMMON, RARE)

TYPE_ATTACK = "attack"
TYPE_SKILL = "skill"
TYPE_POWER = "power"

TYPE_LABELS = {TYPE_ATTACK: "攻击", TYPE_SKILL: "技能", TYPE_POWER: "能力"}

RARITY_LABELS = {STARTER: "初始", COMMON: "常见", UNCOMMON: "不常见", RARE: "稀有"}

# Reward rarity roll: one roll per offered card, so the three choices are independent.
# These two thresholds are the whole knob: rare up to 8%, uncommon up to 40%, common above.
RARE_CHANCE = 0.08
UNCOMMON_CHANCE = 0.40

# effect ops understood by backend.domain.combat
OP_DAMAGE = "damage"
OP_DAMAGE_MULTI = "damage_multi"
OP_AOE = "aoe_damage"
OP_BLOCK = "block"
OP_DRAW = "draw"
OP_ENERGY = "energy"
OP_STATUS_ENEMY = "status_enemy"
OP_STATUS_ALL_ENEMIES = "status_all_enemies"
OP_STATUS_SELF = "status_self"
OP_POISON = "poison_enemy"
OP_SELF_DAMAGE = "self_damage"
OP_HEAL = "heal"
OP_DAMAGE_FROM_BLOCK = "damage_from_block"
OP_DETONATE = "detonate_poison"
OP_THORNS = "thorns"
OP_ENERGY_NEXT = "energy_next"
OP_STUN = "stun"

CARD_DEFS = {
    "strike": {
        "name": "打击", "cost": 1, "type": TYPE_ATTACK, "rarity": STARTER,
        "effects": [{"op": OP_DAMAGE, "value": 6}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 9}]},
    },
    "defend": {
        "name": "防御", "cost": 1, "type": TYPE_SKILL, "rarity": STARTER,
        "effects": [{"op": OP_BLOCK, "value": 5}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 8}]},
    },
    "bash": {
        "name": "破防", "cost": 2, "type": TYPE_ATTACK, "rarity": STARTER,
        "effects": [{"op": OP_DAMAGE, "value": 8}, {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 10}, {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 3}]},
    },
    "cleave": {
        "name": "横扫", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_AOE, "value": 8}],
        "upgrade": {"effects": [{"op": OP_AOE, "value": 11}]},
    },
    "twin_strike": {
        "name": "连击", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE_MULTI, "value": 5, "hits": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE_MULTI, "value": 7, "hits": 2}]},
    },
    "iron_wave": {
        "name": "铁波", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE, "value": 5}, {"op": OP_BLOCK, "value": 5}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 7}, {"op": OP_BLOCK, "value": 7}]},
    },
    "shrug_it_off": {
        "name": "耸肩", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_BLOCK, "value": 8}, {"op": OP_DRAW, "value": 1}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 11}, {"op": OP_DRAW, "value": 1}]},
    },
    "pommel_strike": {
        "name": "剑柄打击", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE, "value": 9}, {"op": OP_DRAW, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 9}, {"op": OP_DRAW, "value": 2}]},
    },
    "flex": {
        "name": "屈伸", "cost": 0, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 2}],
        "upgrade": {"effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 4}]},
    },
    "poison_dart": {
        "name": "淬毒箭", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_POISON, "value": 3}],
        "upgrade": {"effects": [{"op": OP_POISON, "value": 5}]},
    },
    "inflame": {
        "name": "激怒", "cost": 1, "type": TYPE_POWER, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 2}],
        "upgrade": {"effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 3}]},
    },
    "weak_spore": {
        "name": "虚弱孢子", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [{"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 2}],
        "upgrade": {"effects": [{"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 3}]},
    },
    "heavy_blade": {
        "name": "重剑", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 3,
        "effects": [{"op": OP_DAMAGE, "value": 14}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 18}]},
    },
    "energy_surge": {
        "name": "能量涌动", "cost": 0, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2,
        "effects": [{"op": OP_ENERGY, "value": 2}], "exhaust": True,
        "upgrade": {"effects": [{"op": OP_ENERGY, "value": 2}, {"op": OP_DRAW, "value": 1}], "exhaust": True},
    },
    "reckless_charge": {
        "name": "鲁莽冲锋", "cost": 1, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 2,
        "effects": [{"op": OP_DAMAGE, "value": 12}, {"op": OP_SELF_DAMAGE, "value": 3}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 16}, {"op": OP_SELF_DAMAGE, "value": 3}]},
    },
    "second_wind": {
        "name": "二次风", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2,
        "effects": [{"op": OP_DRAW, "value": 3}],
        "upgrade": {"effects": [{"op": OP_DRAW, "value": 3}, {"op": OP_BLOCK, "value": 4}]},
    },
    "battle_trance": {
        "name": "战斗恍惚", "cost": 0, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DRAW, "value": 3}],
        "upgrade": {"effects": [{"op": OP_DRAW, "value": 4}]},
    },
    "body_slam": {
        "name": "撞身", "cost": 1, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 4,
        "effects": [{"op": OP_DAMAGE_FROM_BLOCK}],
        "upgrade": {"cost": 0, "effects": [{"op": OP_DAMAGE_FROM_BLOCK}]},
    },
    "vampiric_strike": {
        "name": "吸血打击", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 4,
        "effects": [{"op": OP_DAMAGE, "value": 8}, {"op": OP_HEAL, "value": 4}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 10}, {"op": OP_HEAL, "value": 6}]},
    },
    "whirlwind": {
        "name": "旋风斩", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_AOE, "value": 6}, {"op": OP_AOE, "value": 6}],
        "upgrade": {"effects": [{"op": OP_AOE, "value": 8}, {"op": OP_AOE, "value": 8}]},
    },
    "poison_blade": {
        "name": "毒刃", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE, "value": 4}, {"op": OP_POISON, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 6}, {"op": OP_POISON, "value": 3}]},
    },
    "flurry": {
        "name": "乱舞", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE_MULTI, "value": 3, "hits": 3}],
        "upgrade": {"effects": [{"op": OP_DAMAGE_MULTI, "value": 4, "hits": 3}]},
    },
    "charge_up": {
        "name": "蓄能", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_ENERGY_NEXT, "value": 1}, {"op": OP_DRAW, "value": 1}],
        "upgrade": {"effects": [{"op": OP_ENERGY_NEXT, "value": 2}, {"op": OP_DRAW, "value": 1}]},
    },
    "rend": {
        "name": "撕裂", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 1,
        "effects": [{"op": OP_DAMAGE, "value": 5}, {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 7}, {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 2}]},
    },
    "detonate": {
        "name": "引爆", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 1,
        "effects": [{"op": OP_DETONATE, "multiplier": 1}],
        "upgrade": {"effects": [{"op": OP_DETONATE, "multiplier": 2}]},
    },
    "thorn_armor": {
        "name": "荆棘甲", "cost": 2, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 1,
        "effects": [{"op": OP_BLOCK, "value": 6}, {"op": OP_THORNS, "value": 3}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 9}, {"op": OP_THORNS, "value": 4}]},
    },
    "meditate": {
        "name": "冥想", "cost": 0, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 1,
        "effects": [{"op": OP_ENERGY_NEXT, "value": 2}], "exhaust": True,
        "upgrade": {"effects": [{"op": OP_ENERGY_NEXT, "value": 3}]},
    },
    "toxic_cloud": {
        "name": "毒云", "cost": 2, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2,
        "effects": [{"op": OP_STATUS_ALL_ENEMIES, "status": POISON, "value": 3}],
        "upgrade": {"effects": [{"op": OP_STATUS_ALL_ENEMIES, "status": POISON, "value": 4}]},
    },
    "skull_bash": {
        "name": "重击", "cost": 3, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_DAMAGE, "value": 10}, {"op": OP_STUN, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 13}, {"op": OP_STUN, "value": 1}]},
    },
    "blood_rage": {
        "name": "血怒", "cost": 1, "type": TYPE_SKILL, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_SELF_DAMAGE, "value": 3}, {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 3}],
        "upgrade": {"effects": [{"op": OP_SELF_DAMAGE, "value": 3}, {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 4}]},
    },
    "finisher": {
        "name": "终结技", "cost": 3, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_DAMAGE, "value": 24}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 30}]},
    },
    "thorn_field": {
        "name": "荆棘领域", "cost": 2, "type": TYPE_POWER, "rarity": RARE, "unlock_floor": 4,
        "effects": [{"op": OP_THORNS, "value": 5}, {"op": OP_BLOCK, "value": 10}],
        "upgrade": {"effects": [{"op": OP_THORNS, "value": 6}, {"op": OP_BLOCK, "value": 14}]},
    },
}

EXPANSION_CARDS = {
    "heavy_cleave": {
        "name": "大横扫", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 2,
        "effects": [{"op": OP_AOE, "value": 7}],
        "upgrade": {"effects": [{"op": OP_AOE, "value": 10}]},
    },
    "poison_blade": {
        "name": "毒刃", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE, "value": 4}, {"op": OP_POISON, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 6}, {"op": OP_POISON, "value": 3}]},
    },
    "iron_wall": {
        "name": "铁壁", "cost": 2, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [{"op": OP_BLOCK, "value": 12}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 16}]},
    },
    "battle_cry": {
        "name": "战斗怒吼", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [
            {"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 1},
            {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 1},
        ],
        "upgrade": {"effects": [
            {"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 2},
            {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 1},
        ]},
    },
    "taunt": {
        "name": "挑衅", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 2}, {"op": OP_BLOCK, "value": 6}],
        "upgrade": {"effects": [{"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 2}, {"op": OP_BLOCK, "value": 9}]},
    },
    "blood_price": {
        "name": "血偿", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_SELF_DAMAGE, "value": 4}, {"op": OP_DAMAGE, "value": 18}],
        "upgrade": {"effects": [{"op": OP_SELF_DAMAGE, "value": 3}, {"op": OP_DAMAGE, "value": 22}]},
    },
    "energy_draught": {
        "name": "能量药剂", "cost": 0, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2, "exhaust": True,
        "effects": [{"op": OP_ENERGY, "value": 1}, {"op": OP_DRAW, "value": 2}],
        "upgrade": {"effects": [{"op": OP_ENERGY, "value": 2}, {"op": OP_DRAW, "value": 2}], "exhaust": True},
    },
    "claw_flurry": {
        "name": "连环爪", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 0,
        "effects": [{"op": OP_DAMAGE_MULTI, "value": 3, "hits": 4}],
        "upgrade": {"effects": [{"op": OP_DAMAGE_MULTI, "value": 4, "hits": 4}]},
    },
    "steady_guard": {
        "name": "蓄势", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "effects": [{"op": OP_BLOCK, "value": 7}, {"op": OP_ENERGY, "value": 1}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 10}, {"op": OP_ENERGY, "value": 1}]},
    },
    "overwhelm": {
        "name": "猛击", "cost": 3, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "effects": [{"op": OP_DAMAGE, "value": 20}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 26}]},
    },
}
CARD_DEFS.update(EXPANSION_CARDS)

# Second content batch: cards built around the six mechanics (strength/vulnerable/weak/poison/
# thorns/stun) plus poison detonation and banked energy. Effects use only the ops in OP_HINTS,
# so describe() renders them without any new code.
EXPANSION_2_CARDS = {
    # Quirky batch: every card is built on the six mechanics, and every card carries one line of
    # deadpan flavour text the UI shows next to the rules text.
    "poke_and_run": {
        "name": "戳一下就跑", "cost": 0, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "flavor": "力气不大，胜在跑得快。跑之前戳一下也算出手。",
        "effects": [{"op": OP_DAMAGE, "value": 3}, {"op": OP_DRAW, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 5}, {"op": OP_DRAW, "value": 1}]},
    },
    "between_teeth": {
        "name": "牙缝里的毒", "cost": 1, "type": TYPE_ATTACK, "rarity": COMMON, "unlock_floor": 0,
        "flavor": "蛇咬你一口，顺便把上周的晚饭也吐给你。",
        "effects": [{"op": OP_DAMAGE, "value": 4}, {"op": OP_POISON, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 6}, {"op": OP_POISON, "value": 3}]},
    },
    "hedgehog_hug": {
        "name": "刺猬抱抱", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 0,
        "flavor": "抱一下可以，别用力。",
        "effects": [{"op": OP_BLOCK, "value": 6}, {"op": OP_THORNS, "value": 1}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 9}, {"op": OP_THORNS, "value": 2}]},
    },
    "catch_breath": {
        "name": "先喘口气", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 2,
        "flavor": "深渊也很累，大家都喘口气。",
        "effects": [{"op": OP_DRAW, "value": 2}, {"op": OP_ENERGY_NEXT, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DRAW, "value": 2}, {"op": OP_ENERGY_NEXT, "value": 2}]},
    },
    "tomorrow": {
        "name": "拖到明天", "cost": 1, "type": TYPE_SKILL, "rarity": COMMON, "unlock_floor": 1,
        "flavor": "明天一定还手。真的。",
        "effects": [{"op": OP_BLOCK, "value": 6}, {"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 1}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 8}, {"op": OP_STATUS_ALL_ENEMIES, "status": WEAK, "value": 2}]},
    },
    "shout": {
        "name": "喊一嗓子", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2,
        "flavor": "士气这东西，喊大声点就有了。",
        "effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 2}, {"op": OP_BLOCK, "value": 5}],
        "upgrade": {"effects": [{"op": OP_STATUS_SELF, "status": STRENGTH, "value": 3}, {"op": OP_BLOCK, "value": 8}]},
    },
    "nibble_battery": {
        "name": "偷吃一口电池", "cost": 1, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 2,
        "flavor": "味道像铁锈，但精神很好。",
        "effects": [{"op": OP_DAMAGE, "value": 7}, {"op": OP_ENERGY_NEXT, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 9}, {"op": OP_ENERGY_NEXT, "value": 1}]},
    },
    "cheap_shot": {
        "name": "下三滥连打", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 3,
        "flavor": "江湖规矩？没听说过。",
        "effects": [{"op": OP_DAMAGE_MULTI, "value": 3, "hits": 3}, {"op": OP_POISON, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE_MULTI, "value": 4, "hits": 3}, {"op": OP_POISON, "value": 3}]},
    },
    "brick": {
        "name": "一板砖", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 3,
        "flavor": "够重就不动了，问题解决。",
        "effects": [{"op": OP_DAMAGE, "value": 11}, {"op": OP_STUN, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 14}, {"op": OP_STUN, "value": 1}]},
    },
    "fresh_detonation": {
        "name": "现拉现爆", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 2,
        "flavor": "新鲜出炉，趁热。",
        "effects": [{"op": OP_POISON, "value": 3}, {"op": OP_DETONATE, "multiplier": 1}],
        "upgrade": {"effects": [{"op": OP_POISON, "value": 4}, {"op": OP_DETONATE, "multiplier": 2}]},
    },
    "cactus_coat": {
        "name": "仙人掌外套", "cost": 1, "type": TYPE_POWER, "rarity": UNCOMMON, "unlock_floor": 1,
        "flavor": "冬天保暖，夏天扎人。",
        "effects": [{"op": OP_THORNS, "value": 2}],
        "upgrade": {"effects": [{"op": OP_THORNS, "value": 3}]},
    },
    "blood_for_change": {
        "name": "用血换点零钱", "cost": 0, "type": TYPE_SKILL, "rarity": RARE, "unlock_floor": 3, "exhaust": True,
        "flavor": "老板说血不值钱，但可以找零。",
        "effects": [
            {"op": OP_SELF_DAMAGE, "value": 5},
            {"op": OP_ENERGY, "value": 2},
            {"op": OP_DRAW, "value": 2},
        ],
        "upgrade": {
            "exhaust": True,
            "effects": [
                {"op": OP_SELF_DAMAGE, "value": 3},
                {"op": OP_ENERGY, "value": 2},
                {"op": OP_DRAW, "value": 3},
            ],
        },
    },
    "hedgehog_meeting": {
        "name": "刺猬开会", "cost": 2, "type": TYPE_POWER, "rarity": RARE, "unlock_floor": 4,
        "flavor": "议程只有一项：扎谁。决议：都扎。",
        "effects": [{"op": OP_THORNS, "value": 6}, {"op": OP_BLOCK, "value": 6}],
        "upgrade": {"effects": [{"op": OP_THORNS, "value": 8}, {"op": OP_BLOCK, "value": 9}]},
    },
    "yesterdays_charge": {
        "name": "昨天充的电", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 3,
        "flavor": "昨晚存的电，今早来办事。",
        "effects": [{"op": OP_DAMAGE, "value": 12}, {"op": OP_ENERGY_NEXT, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 16}, {"op": OP_ENERGY_NEXT, "value": 3}]},
    },
    "orthopedics": {
        "name": "骨科预约", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 4,
        "flavor": "医生，这位先生的骨头排了号。",
        "effects": [
            {"op": OP_DAMAGE, "value": 10},
            {"op": OP_STUN, "value": 1},
            {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 1},
        ],
        "upgrade": {
            "effects": [
                {"op": OP_DAMAGE, "value": 13},
                {"op": OP_STUN, "value": 1},
                {"op": OP_STATUS_ENEMY, "status": VULNERABLE, "value": 2},
            ],
        },
    },
    # 一张特别的牌：卡面用了网络梗图「肘击·牢大」（assets/svg/card_art_elbow.svg），
    # 版权归原作者，仅用于本项目的课程演示，公开发布请替换。
    "elbow": {
        "name": "肘击", "cost": 1, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 0,
        "flavor": "裁判没看见。就算看见了，他也不敢吹。",
        "art": "card_art_elbow",
        "effects": [{"op": OP_DAMAGE, "value": 8}, {"op": OP_SELF_DAMAGE, "value": 2}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 11}, {"op": OP_SELF_DAMAGE, "value": 2}]},
    },
}
CARD_DEFS.update(EXPANSION_2_CARDS)

# Third batch: 鬼畜区 picks + the one meme card that survived the first review. Text-only on
# purpose (the jokes are situations/audio, not a person's face); every effect reuses existing ops.
MEME_CARDS = {
    "cheese_leopard": {
        "name": "芝士雪豹", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 2,
        "flavor": "它不是雪豹，它是芝士雪豹。听起来很有学问。",
        "effects": [{"op": OP_DAMAGE, "value": 12}, {"op": OP_DRAW, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 15}, {"op": OP_DRAW, "value": 1}]},
    },
    "jump_machine": {
        "name": "跳楼机", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 1,
        "flavor": "baby 我们鬼畜区好像跳楼机。上去的时候很爽，下来的时候很疼。",
        "effects": [{"op": OP_DAMAGE, "value": 18}, {"op": OP_SELF_DAMAGE, "value": 6}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 22}, {"op": OP_SELF_DAMAGE, "value": 5}]},
    },
    "triple_like": {
        "name": "一键三连", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 1, "exhaust": True,
        "flavor": "点赞、投币、收藏，一个都不能少。",
        "effects": [
            {"op": OP_ENERGY, "value": 1},
            {"op": OP_DRAW, "value": 1},
            {"op": OP_BLOCK, "value": 4},
        ],
        "upgrade": {
            "exhaust": True,
            "effects": [
                {"op": OP_ENERGY, "value": 1},
                {"op": OP_DRAW, "value": 2},
                {"op": OP_BLOCK, "value": 6},
            ],
        },
    },
    "single_loop": {
        "name": "单曲循环", "cost": 2, "type": TYPE_ATTACK, "rarity": RARE, "unlock_floor": 2, "exhaust": True,
        "flavor": "再听一遍。再听一遍。再听一遍。",
        "effects": [{"op": OP_DAMAGE, "value": 6}, {"op": OP_STUN, "value": 1}],
        "upgrade": {"effects": [{"op": OP_DAMAGE, "value": 9}, {"op": OP_STUN, "value": 1}], "exhaust": True},
    },
    # 卡面与音效是按用户要求接入的网络素材；用户声明已获得本人授权，这属于项目方的责任，
    # 代码侧只负责展示：art 走 card_art_chicken，打出时由 store 播 chicken_quote 采样。
    "chicken_beauty": {
        "name": "鸡你太美", "cost": 2, "type": TYPE_ATTACK, "rarity": UNCOMMON, "unlock_floor": 1,
        "flavor": "你干嘛～哎哟！",
        "art": "card_art_chicken",
        "effects": [{"op": OP_DAMAGE_MULTI, "value": 4, "hits": 4}],
        "upgrade": {"effects": [{"op": OP_DAMAGE_MULTI, "value": 5, "hits": 4}]},
    },
    # 自指的一张牌：胆子（力量）+ 肥嘟嘟（格挡）。卡名短，整句话在风味文本里。
    "fish_guts": {
        "name": "胆子肥嘟嘟", "cost": 1, "type": TYPE_SKILL, "rarity": UNCOMMON, "unlock_floor": 1,
        "flavor": "你的胆子真是肥嘟嘟的。",
        "art": "card_art_fish",
        "effects": [{"op": OP_BLOCK, "value": 6}, {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 2}],
        "upgrade": {"effects": [{"op": OP_BLOCK, "value": 9}, {"op": OP_STATUS_SELF, "status": STRENGTH, "value": 3}]},
    },
}
CARD_DEFS.update(MEME_CARDS)


# The classic 10-card start. Demo cards (肘击, then 鸡你太美) have been added here temporarily and
# removed again; the tuned baseline keeps the opening hand predictable.
STARTER_DECK = ["strike", "strike", "strike", "strike", "strike", "defend", "defend", "defend", "defend", "bash"]

OP_HINTS = {
    OP_DAMAGE: "造成 {value} 点伤害",
    OP_DAMAGE_MULTI: "造成 {hits} 次 {value} 点伤害",
    OP_AOE: "对所有敌人造成 {value} 点伤害",
    OP_BLOCK: "获得 {value} 点格挡",
    OP_DRAW: "抽 {value} 张牌",
    OP_ENERGY: "获得 {value} 点能量",
    OP_SELF_DAMAGE: "失去 {value} 点生命",
    OP_HEAL: "回复 {value} 点生命",
    OP_DAMAGE_FROM_BLOCK: "造成等同于当前格挡的伤害",
    OP_DETONATE: "引爆中毒，造成 {multiplier} 倍层数的伤害",
    OP_THORNS: "获得 {value} 层荆棘（被攻击时反弹）",
    OP_ENERGY_NEXT: "下回合获得 {value} 点能量",
    OP_STUN: "使目标眩晕 {value} 回合",
}


def card_def(card_id: str) -> dict:
    return CARD_DEFS[card_id]


def card_name(card_id: str) -> str:
    return CARD_DEFS[card_id]["name"]


def cost_of(card_id: str, upgraded: bool) -> int:
    definition = CARD_DEFS[card_id]
    if upgraded and "cost" in definition.get("upgrade", {}):
        return definition["upgrade"]["cost"]
    return definition["cost"]


def effects_of(card_id: str, upgraded: bool) -> list:
    definition = CARD_DEFS[card_id]
    if upgraded:
        return list(definition.get("upgrade", {}).get("effects", definition["effects"]))
    return list(definition["effects"])


def exhausts(card_id: str, upgraded: bool) -> bool:
    definition = CARD_DEFS[card_id]
    if upgraded and "exhaust" in definition.get("upgrade", {}):
        return bool(definition["upgrade"]["exhaust"])
    return bool(definition.get("exhaust", False))


def describe(card_id: str, upgraded: bool) -> str:
    parts = []
    for effect in effects_of(card_id, upgraded):
        op = effect["op"]
        if op in (OP_STATUS_ENEMY, OP_STATUS_ALL_ENEMIES):
            status = effect["status"]
            from .entities import STATUS_LABELS

            scope = "所有敌人" if op == OP_STATUS_ALL_ENEMIES else "目标"
            parts.append(f"给予{scope} {effect['value']} 层{STATUS_LABELS[status]}")
        elif op == OP_STATUS_SELF:
            from .entities import STATUS_LABELS

            parts.append(f"获得 {effect['value']} 层{STATUS_LABELS[effect['status']]}")
        elif op == OP_POISON:
            parts.append(f"给予目标 {effect['value']} 层中毒")
        else:
            parts.append(OP_HINTS[op].format(**effect))
    text = "，".join(parts)
    return text + ("。" if not text.endswith("。") else "")


def card_label(card: CardInstance) -> str:
    name = card_name(card.card_id)
    return name + "+" if card.upgraded else name


def reward_pool(floor: int, rarity_roll: callable) -> list:
    """Pick the card ids available as a reward at this floor, out of the rolled rarity bucket."""
    available = [
        cid for cid, d in CARD_DEFS.items()
        if d["rarity"] != STARTER and int(d.get("unlock_floor", 0)) <= floor
    ]
    roll = rarity_roll()
    if roll < RARE_CHANCE:
        bucket = [cid for cid in available if CARD_DEFS[cid]["rarity"] == RARE]
    elif roll < UNCOMMON_CHANCE:
        bucket = [cid for cid in available if CARD_DEFS[cid]["rarity"] == UNCOMMON]
    else:
        bucket = [cid for cid in available if CARD_DEFS[cid]["rarity"] == COMMON]
    return sorted(bucket or available)
