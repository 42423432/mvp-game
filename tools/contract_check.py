"""Contract sentinel for the additive fields the result screen and deck drawer rely on.

The unittest suite lives under tests/ and is intentionally not touched by feature commits, so the
checks that pin a *contract* change live here instead: deterministic domain-level assertions, no
server and no browser. Run it after changing projector.py / dto.py / run_state.py:

    python tools/contract_check.py

Exit code 1 means the contract moved in a way a client would notice.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, ".pylibs"))

from backend.api import schema_v2  # noqa: E402
from backend.domain import cards as cardlib  # noqa: E402
from backend.domain import combat as combatus  # noqa: E402
from backend.domain import game_state, mapgen  # noqa: E402
from backend.domain import story as storylib  # noqa: E402
from backend.domain.entities import POISON, CardInstance  # noqa: E402
from backend.domain.run_state import RunState  # noqa: E402
from backend.service import projector  # noqa: E402
from shared.contract import codec, dto  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    if condition:
        print(f"ok   {name}")
    else:
        print(f"FAIL {name}  {detail}")
        FAILURES.append(name)


def fresh_run(seed=5):
    return game_state.new_run("contract-check", "classic", seed)


def start_battle(run, enemies=("slime",)):
    run.screen = "combat"
    run.pending.setdefault("combat_kind", mapgen.BATTLE)
    events = []
    combatus.start_combat(run, list(enemies), events)
    return run.combat


def main():
    # ---- 1. damage counters cap at the life actually removed -------------------------------
    run = fresh_run()
    combat = start_battle(run)
    enemy = combat.enemies[0]
    enemy.hp = enemy.max_hp = 3
    dealt_before = run.stats["damage_dealt"]
    events = []
    combatus.damage_enemy(run, enemy, 20, events)
    check("overkill enemy damage counts 3, not 20", run.stats["damage_dealt"] - dealt_before == 3,
          run.stats["damage_dealt"] - dealt_before)
    check("damage event hp_loss is the life removed", events[0]["hp_loss"] == 3, events[0]["hp_loss"])

    run = fresh_run()
    start_battle(run)
    run.hp = 5
    taken_before = run.stats["damage_taken"]
    events = []
    combatus.damage_player(run, 20, events, source="check")
    check("overkill player damage counts 5, not 20", run.stats["damage_taken"] - taken_before == 5,
          run.stats["damage_taken"] - taken_before)
    check("player damage event hp_loss is the life removed", events[0]["hp_loss"] == 5, events[0]["hp_loss"])

    # ---- 2. damage over time uses the same capped rule -------------------------------------
    run = fresh_run()
    combat = start_battle(run)
    enemy = combat.enemies[0]
    enemy.hp = enemy.max_hp = 3
    enemy.statuses[POISON] = 20
    dot_before = run.stats["damage_dealt"]
    combatus._tick_poison(run, enemy, [], False)
    check("poison tick counts 3, not 20", run.stats["damage_dealt"] - dot_before == 3,
          run.stats["damage_dealt"] - dot_before)

    run = fresh_run()
    start_battle(run)
    run.hp = 5
    run.combat.player.statuses[POISON] = 20
    taken_before = run.stats["damage_taken"]
    combatus._tick_poison(run, run.combat.player, [], True)
    check("player poison counts 5, not 20", run.stats["damage_taken"] - taken_before == 5,
          run.stats["damage_taken"] - taken_before)

    # ---- 3. counters that only fire on the right path --------------------------------------
    run = fresh_run()
    start_battle(run)
    combatus.end_turn(run)
    check("ending a turn counts a turn", run.stats["turns_played"] == 1, run.stats["turns_played"])

    run = fresh_run()
    run.pending = {"combat_kind": mapgen.ELITE}
    run.screen = "combat"
    start_battle(run, ("warden",))
    for foe in run.combat.enemies:
        foe.hp = 0
    run.combat.phase = "won"
    game_state._post_action(run, [])
    check("elite kill counted when the fight is won", run.stats["elites_killed"] == 1, run.stats["elites_killed"])

    run = fresh_run()
    run.pending = {"combat_kind": mapgen.ELITE}
    run.screen = "combat"
    start_battle(run, ("warden",))
    run.combat.phase = "lost"
    game_state._post_action(run, [])
    check("elite kill not counted when the fight is lost", run.stats["elites_killed"] == 0, run.stats["elites_killed"])

    run = fresh_run()
    run.pending = {"combat_kind": mapgen.BATTLE}
    run.screen = "combat"
    start_battle(run)
    run.combat.phase = "won"
    game_state._post_action(run, [])
    check("winning a battle earns gold", run.stats["gold_earned"] > 0, run.stats["gold_earned"])

    # ---- 4. the projected stats block is exactly the contract ------------------------------
    state = projector.project(fresh_run())
    check("projected stats keys match the contract",
          tuple(sorted(state["session"]["stats"])) == tuple(sorted(dto.STAT_KEYS)),
          sorted(state["session"]["stats"]))
    check("projected state validates", dto.validate_state(state) == [], dto.validate_state(state))
    codec.decode_state(state)  # raises ContractError if the shape drifted
    check("codec accepts the projected state", True)

    # ---- 5. old saves still load and project cleanly ---------------------------------------
    old_data = fresh_run().to_dict()
    old_data.pop("stats", None)
    old_data.pop("version", None)
    restored = RunState.from_dict(old_data)
    check("old save without stats reads as zeros",
          set(restored.stats) == set(dto.STAT_KEYS) and not any(restored.stats.values()), restored.stats)
    check("old save projects to a valid DTO", dto.validate_state(projector.project(restored)) == [],
          dto.validate_state(projector.project(restored)))

    # ---- 6. an old backend's deck shape must still validate --------------------------------
    legacy = json.loads(codec.dumps(state))
    legacy["session"].pop("stats", None)
    for card in legacy["session"]["deck"]:
        for key in ("cost", "type", "desc"):
            card.pop(key, None)
    check("old deck shape still validates (feature detect)", dto.validate_state(legacy) == [],
          dto.validate_state(legacy))

    mixed = json.loads(codec.dumps(state))
    mixed["session"]["deck"][1].pop("cost", None)
    check("the new deck shape is enforced once the server sends it", dto.validate_state(mixed) != [], "no problem reported")

    # ---- 7. v2 and the v1-on-v2 compatibility layer pass the additions through --------------
    run = fresh_run()
    start_battle(run)
    live = projector.project(run)
    round_trip = schema_v2.from_v2_state(schema_v2.to_v2_state(live))
    check("v2 round trip validates", dto.validate_state(round_trip) == [], dto.validate_state(round_trip))
    check("v2 round trip keeps stats", round_trip["session"]["stats"] == live["session"]["stats"])
    check("v2 round trip keeps deck cost", round_trip["session"]["deck"][0]["cost"] == live["session"]["deck"][0]["cost"])
    check("v2 round trip keeps pile_cards", round_trip["combat"]["pile_cards"] == live["combat"]["pile_cards"])

    # ---- 8. content: flavour text reaches the client, events stay playable ------------------
    flavored = [card_id for card_id, definition in cardlib.CARD_DEFS.items() if definition.get("flavor")]
    check("cards with flavour text exist", len(flavored) >= 15, len(flavored))
    missing_flavor = [card_id for card_id in flavored if not projector._card_payload(card_id).get("flavor")]
    check("flavour text reaches the choice card payload", missing_flavor == [], missing_flavor[:3])

    run = fresh_run()
    run.deck.append(CardInstance(run.next_uid(), flavored[0]))
    deck_state = projector.project(run)["session"]["deck"]
    check("flavour text reaches the deck DTO",
          any(card.get("flavor") for card in deck_state), [card.get("flavor") for card in deck_state if card.get("flavor")][:2])

    unreadable = [card_id for card_id in cardlib.CARD_DEFS
                  if not cardlib.describe(card_id, False) or not cardlib.describe(card_id, True)]
    check("every card describes both levels", unreadable == [], unreadable[:3])

    missing_faces = [
        definition["art"] for definition in cardlib.CARD_DEFS.values()
        if definition.get("art")
        and not os.path.exists(os.path.join(ROOT, "assets", "generated", definition["art"] + ".png"))
    ]
    check("every custom card face has its PNG", missing_faces == [], missing_faces)

    bad_events = []
    for event_id, event in storylib.EVENTS.items():
        options = event.get("options") or []
        if not event.get("name") or not event.get("text") or len(options) < 2:
            bad_events.append(event_id)
            continue
        for option in options:
            if not option.get("label") or not option.get("detail") or not option.get("effects"):
                bad_events.append(event_id + ":" + str(option.get("label")))
    check("every event has text and at least two priced options", bad_events == [], bad_events[:3])

    pool_problems = []
    for floor in range(1, 5):
        pool = storylib.pool_for_floor(floor)
        if not pool:
            pool_problems.append(f"floor {floor}: empty")
        for event_id in pool:
            if int(storylib.EVENTS[event_id].get("min_floor", 0)) > floor:
                pool_problems.append(f"floor {floor}: {event_id} too deep")
    check("event pool is non-empty and respects min_floor", pool_problems == [], pool_problems[:3])

    # ---- 9. reward rarity roll: one roll per card, thresholds honoured ----------------------
    def bucket_rarity(roll_value):
        pool = cardlib.reward_pool(3, lambda: roll_value)
        return {cardlib.CARD_DEFS[card_id]["rarity"] for card_id in pool}

    check("rare threshold picks rare cards", bucket_rarity(0.01) == {cardlib.RARE}, bucket_rarity(0.01))
    check("uncommon threshold picks uncommon cards", bucket_rarity(0.20) == {cardlib.UNCOMMON}, bucket_rarity(0.20))
    check("common threshold picks common cards", bucket_rarity(0.90) == {cardlib.COMMON}, bucket_rarity(0.90))
    check("every rarity has a label", set(cardlib.RARITY_LABELS) == set(cardlib.RARITY_ORDER), cardlib.RARITY_LABELS)

    # ---- 10. meta level: small permanent bonuses, level 1 stays the tuned baseline ----------
    from backend.domain.run_state import meta_bonus

    check("level 1 grants no bonus", meta_bonus(1) == {"max_hp": 0, "gold": 0}, meta_bonus(1))
    check("level 5 grants +2 hp / +8 gold", meta_bonus(5) == {"max_hp": 2, "gold": 8}, meta_bonus(5))
    check("level 10 grants +4 hp / +18 gold", meta_bonus(10) == {"max_hp": 4, "gold": 18}, meta_bonus(10))
    check("bonus clamps caps and garbage", meta_bonus(999) == {"max_hp": 5, "gold": 20} and
          meta_bonus("bad") == {"max_hp": 0, "gold": 0}, (meta_bonus(999), meta_bonus("bad")))

    boosted = game_state.new_run("meta-check", level=10)
    check("level 10 run starts boosted", (boosted.max_hp, boosted.hp, boosted.gold, boosted.meta_level) == (68, 68, 93, 10),
          (boosted.max_hp, boosted.hp, boosted.gold, boosted.meta_level))

    print()
    if FAILURES:
        print(f"FAILED ({len(FAILURES)}): " + ", ".join(FAILURES))
        return 1
    print("OK: contract additions behave, old saves and old deck shapes still pass, content stays playable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
