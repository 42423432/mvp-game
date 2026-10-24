"""What a view is allowed to see. Plain data, already localised, no model references."""

from dataclasses import dataclass, field


@dataclass
class HandCard:
    index: int
    uid: str
    name: str
    cost: int
    desc: str
    kind: str
    playable: bool
    targeted: bool
    rarity: str = "starter"


@dataclass
class EnemyView:
    index: int
    eid: str
    name: str
    hp: int
    max_hp: int
    block: int
    intent: str
    statuses: str
    alive: bool
    def_id: str = ""


@dataclass
class ChoiceView:
    index: int
    label: str
    detail: str
    enabled: bool = True
    card: dict = None
    kind: str = ""


@dataclass
class LogLine:
    text: str
    style: str = "info"


@dataclass
class ViewModel:
    screen: str
    title: str
    subtitle: str
    hp: int
    max_hp: int
    gold: int
    energy_label: str
    block: int
    statuses: str
    relics: list = field(default_factory=list)
    hand: list = field(default_factory=list)
    enemies: list = field(default_factory=list)
    choices: list = field(default_factory=list)
    log: list = field(default_factory=list)
    piles: dict = field(default_factory=dict)
    hud: dict = field(default_factory=dict)
    deck_size: int = 0
    target_prompt: str = ""
    outcome: str = ""
    turn: int = 0
    story: dict = None
    potions: list = field(default_factory=list)

    @property
    def hp_label(self) -> str:
        return f"{self.hp}/{self.max_hp}"
