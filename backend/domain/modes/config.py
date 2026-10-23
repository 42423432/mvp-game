"""A gameplay mode is configuration plus a seed policy - never a copy of the rules."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModeConfig:
    name: str
    floors_total: int
    elite_floors: tuple
    boss_floors: tuple
    boss_every: int
    node_choices: int
    reward_cards: int
    hp_scale_base: float
    hp_scale_per_floor: float
    endless: bool
    daily: bool
