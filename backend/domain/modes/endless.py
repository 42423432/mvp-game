from .config import ModeConfig

CONFIG = ModeConfig(
    name="endless",
    floors_total=5,
    elite_floors=(3,),
    boss_floors=(5,),
    boss_every=5,
    node_choices=2,
    reward_cards=3,
    hp_scale_base=1.0,
    hp_scale_per_floor=0.18,
    endless=True,
    daily=False,
)
