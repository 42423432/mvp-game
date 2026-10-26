"""Runtime entities and their JSON form (the only serialization the domain owns)."""

from dataclasses import dataclass, field

STRENGTH = "strength"
VULNERABLE = "vulnerable"
WEAK = "weak"
POISON = "poison"
THORNS = "thorns"
STUN = "stun"

STATUS_LABELS = {
    STRENGTH: "力量",
    VULNERABLE: "易伤",
    WEAK: "虚弱",
    POISON: "中毒",
    THORNS: "荆棘",
    STUN: "眩晕",
}

DECAYING = (VULNERABLE, WEAK)


def bump(statuses: dict, key: str, amount: int) -> None:
    statuses[key] = max(0, int(statuses.get(key, 0)) + int(amount))
    if statuses[key] == 0:
        statuses.pop(key, None)


def decay(statuses: dict) -> None:
    for key in DECAYING:
        if statuses.get(key):
            bump(statuses, key, -1)


@dataclass
class CardInstance:
    uid: str
    card_id: str
    upgraded: bool = False

    def to_dict(self) -> dict:
        return {"uid": self.uid, "card_id": self.card_id, "upgraded": self.upgraded}

    @classmethod
    def from_dict(cls, data) -> "CardInstance":
        return cls(data["uid"], data["card_id"], bool(data.get("upgraded", False)))

    def copy(self) -> "CardInstance":
        return CardInstance(self.uid, self.card_id, self.upgraded)


@dataclass
class PlayerState:
    block: int = 0
    energy: int = 3
    max_energy: int = 3
    statuses: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"block": self.block, "energy": self.energy, "max_energy": self.max_energy, "statuses": dict(self.statuses)}

    @classmethod
    def from_dict(cls, data) -> "PlayerState":
        data = data or {}
        return cls(
            block=int(data.get("block", 0)),
            energy=int(data.get("energy", 3)),
            max_energy=int(data.get("max_energy", 3)),
            statuses={k: int(v) for k, v in (data.get("statuses") or {}).items()},
        )


@dataclass
class EnemyState:
    eid: str
    def_id: str
    name: str
    hp: int
    max_hp: int
    block: int = 0
    statuses: dict = field(default_factory=dict)
    pattern: list = field(default_factory=list)
    pattern_index: int = 0
    intent: dict = field(default_factory=dict)

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def to_dict(self) -> dict:
        return {
            "eid": self.eid,
            "def_id": self.def_id,
            "name": self.name,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "block": self.block,
            "statuses": dict(self.statuses),
            "pattern": list(self.pattern),
            "pattern_index": self.pattern_index,
            "intent": dict(self.intent or {}),
        }

    @classmethod
    def from_dict(cls, data) -> "EnemyState":
        return cls(
            eid=data["eid"],
            def_id=data["def_id"],
            name=data["name"],
            hp=int(data["hp"]),
            max_hp=int(data["max_hp"]),
            block=int(data.get("block", 0)),
            statuses={k: int(v) for k, v in (data.get("statuses") or {}).items()},
            pattern=[dict(item) for item in (data.get("pattern") or [])],
            pattern_index=int(data.get("pattern_index", 0)),
            intent=dict(data.get("intent") or {}),
        )


@dataclass
class CombatState:
    enemies: list = field(default_factory=list)
    hand: list = field(default_factory=list)
    draw: list = field(default_factory=list)
    discard: list = field(default_factory=list)
    exhaust: list = field(default_factory=list)
    player: PlayerState = field(default_factory=PlayerState)
    turn: int = 1
    phase: str = "player"
    energy_next: int = 0
    events: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "enemies": [e.to_dict() for e in self.enemies],
            "hand": [c.to_dict() for c in self.hand],
            "draw": [c.to_dict() for c in self.draw],
            "discard": [c.to_dict() for c in self.discard],
            "exhaust": [c.to_dict() for c in self.exhaust],
            "player": self.player.to_dict(),
            "turn": self.turn,
            "phase": self.phase,
            "energy_next": self.energy_next,
            "events": list(self.events),
        }

    @classmethod
    def from_dict(cls, data) -> "CombatState":
        return cls(
            enemies=[EnemyState.from_dict(item) for item in data.get("enemies") or []],
            hand=[CardInstance.from_dict(item) for item in data.get("hand") or []],
            draw=[CardInstance.from_dict(item) for item in data.get("draw") or []],
            discard=[CardInstance.from_dict(item) for item in data.get("discard") or []],
            exhaust=[CardInstance.from_dict(item) for item in data.get("exhaust") or []],
            player=PlayerState.from_dict(data.get("player")),
            turn=int(data.get("turn", 1)),
            phase=data.get("phase", "player"),
            energy_next=int(data.get("energy_next", 0)),
            events=[dict(e) for e in (data.get("events") or [])],
        )

    def alive_enemies(self) -> list:
        return [e for e in self.enemies if e.alive]

    def find_enemy(self, eid):
        for enemy in self.enemies:
            if enemy.eid == eid:
                return enemy
        return None
