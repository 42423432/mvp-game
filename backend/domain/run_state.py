"""Aggregate root: one play-through, serializable as plain JSON."""

from dataclasses import dataclass, field

from . import modes as modelib
from .entities import CardInstance, CombatState
from .events import trim
from .rng import Rng

START_HP = 64


@dataclass
class RunState:
    session_id: str
    mode: str = modelib.DEFAULT_MODE
    seed: int = 0
    floor: int = 1
    floors_total: int = 5
    hp: int = START_HP
    max_hp: int = START_HP
    gold: int = 0
    deck: list = field(default_factory=list)
    relics: list = field(default_factory=list)
    potions: list = field(default_factory=list)
    rng: Rng = field(default_factory=lambda: Rng(0))
    screen: str = "map"
    combat: object = None
    pending: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    outcome: object = None
    uid_seq: int = 0

    @property
    def config(self):
        return modelib.config_for(self.mode)

    def next_uid(self) -> str:
        self.uid_seq += 1
        return f"c{self.uid_seq}"

    def hp_scale(self) -> float:
        config = self.config
        if not config.endless:
            return config.hp_scale_base
        extra_floors = max(0, self.floor - config.boss_every)
        return config.hp_scale_base + config.hp_scale_per_floor * extra_floors

    def card(self, uid: str):
        return next((card for card in self.deck if card.uid == str(uid)), None)

    def record(self, events: list) -> None:
        self.events = trim(list(self.events) + list(events))

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "mode": self.mode,
            "seed": self.seed,
            "floor": self.floor,
            "floors_total": self.floors_total,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "gold": self.gold,
            "deck": [card.to_dict() for card in self.deck],
            "relics": list(self.relics),
            "potions": list(self.potions),
            "rng": self.rng.to_dict(),
            "screen": self.screen,
            "combat": self.combat.to_dict() if self.combat is not None else None,
            "pending": dict(self.pending),
            "events": list(self.events),
            "outcome": self.outcome,
            "uid_seq": self.uid_seq,
        }

    @classmethod
    def from_dict(cls, data) -> "RunState":
        run = cls(
            session_id=data["session_id"],
            mode=data.get("mode", modelib.DEFAULT_MODE),
            seed=int(data.get("seed", 0)),
            floor=int(data.get("floor", 1)),
            floors_total=int(data.get("floors_total", 5)),
            hp=int(data.get("hp", START_HP)),
            max_hp=int(data.get("max_hp", START_HP)),
            gold=int(data.get("gold", 0)),
            deck=[CardInstance.from_dict(item) for item in data.get("deck") or []],
            relics=list(data.get("relics") or []),
            potions=[p for p in (data.get("potions") or []) if isinstance(p, str)],
            rng=Rng.from_dict(data.get("rng")),
            screen=data.get("screen", "map"),
            pending=dict(data.get("pending") or {}),
            events=[dict(item) for item in data.get("events") or []],
            outcome=data.get("outcome"),
            uid_seq=int(data.get("uid_seq", 0)),
        )
        combat = data.get("combat")
        run.combat = CombatState.from_dict(combat) if combat else None
        return run
