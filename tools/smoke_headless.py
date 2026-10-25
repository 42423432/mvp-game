"""Headless bots: play many runs with no UI and no network, and report balance numbers.

Usage:
    python tools/smoke_headless.py --runs 50
    python tools/smoke_headless.py --runs 20 --mode endless --policy defensive --json
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.domain import cards as cardlib  # noqa: E402
from backend.domain import combat as combatus  # noqa: E402
from backend.domain import game_state, modes  # noqa: E402
from shared.contract import commands as cmdlib  # noqa: E402

ATTACK_OPS = (cardlib.OP_DAMAGE, cardlib.OP_DAMAGE_MULTI, cardlib.OP_AOE, cardlib.OP_DAMAGE_FROM_BLOCK)


def _intent_damage(enemy, intent, combat) -> int:
    """Expected damage of one intent, composite included and buffs/debuffs applied."""
    kind = (intent or {}).get("kind")
    if kind == "composite":
        return sum(_intent_damage(enemy, sub, combat) for sub in intent.get("actions") or [])
    if kind == "attack":
        return combatus.expected_damage(int(intent.get("value", 0)), enemy.statuses, combat.player.statuses)
    if kind == "attack_multi":
        per_hit = combatus.expected_damage(int(intent.get("value", 0)), enemy.statuses, combat.player.statuses)
        return per_hit * int(intent.get("hits", 1))
    return 0


def _incoming_damage(combat) -> int:
    total = 0
    for enemy in combat.enemies:
        if not enemy.alive:
            continue
        total += _intent_damage(enemy, enemy.intent or {}, combat)
    return total


def _is_attack(card) -> bool:
    return any(effect["op"] in ATTACK_OPS for effect in cardlib.effects_of(card.card_id, card.upgraded))


def _is_block(card) -> bool:
    return any(effect["op"] == cardlib.OP_BLOCK for effect in cardlib.effects_of(card.card_id, card.upgraded))


def _pick_card(run, policy: str):
    combat = run.combat
    playable = [c for c in combat.hand if cardlib.cost_of(c.card_id, c.upgraded) <= combat.player.energy]
    if not playable:
        return None
    if policy == "greedy":
        playable.sort(key=lambda c: (not _is_attack(c), cardlib.cost_of(c.card_id, c.upgraded)))
        return playable[0]
    if policy == "defensive":
        incoming = _incoming_damage(combat)
        need_block = incoming > combat.player.block
        blocks = [c for c in playable if _is_block(c)]
        attacks = [c for c in playable if _is_attack(c)]
        if need_block and blocks:
            return blocks[0]
        return (attacks or blocks or playable)[0]
    return run.rng.choice(playable, "bot")


def _visit_shop(run, policy: str) -> None:
    """Buy what the policy values, then leave; the leave slot is always the last one."""
    from backend.domain import shop as shoplib

    for _ in range(4):
        items = shoplib.offers(run.pending.get("shop") or {}, run.gold, run.deck, run.potions)
        if not items:
            break
        choices = [index for index, item in enumerate(items) if item["enabled"] and item["slot"] != "leave"]
        if not choices:
            game_state.apply_command(run, cmdlib.choose_option(len(items) - 1))
            return
        if policy == "greedy":
            target = choices[0]
        elif policy == "defensive":
            blocks = [
                index for index in choices
                if items[index]["slot"] == "card"
                and any("格挡" in items[index]["detail"] for _ in (0,))
            ]
            target = blocks[0] if blocks else choices[0]
        else:
            target = run.rng.choice(choices, "bot_shop")
        game_state.apply_command(run, cmdlib.choose_option(target))
        if run.screen != "shop":
            return
    items = shoplib.offers(run.pending.get("shop") or {}, run.gold, run.deck)
    if items and run.screen == "shop":
        game_state.apply_command(run, cmdlib.choose_option(len(items) - 1))


def _use_potion(run, policy: str) -> bool:
    """Bot potion policy: heal when hurt, fire to finish, guard when a big hit is coming."""
    combat = run.combat
    if combat is None or combat.phase != "player":
        return False
    if "heal" in run.potions and run.hp < run.max_hp * 0.45:
        game_state.apply_command(run, cmdlib.use_potion(run.potions.index("heal"), potion_id="heal"))
        return True
    if "fire" in run.potions:
        alive = combat.alive_enemies()
        if alive and alive[0].hp <= 12:
            game_state.apply_command(
                run, cmdlib.use_potion(run.potions.index("fire"), alive[0].eid, "fire")
            )
            return True
    if policy == "defensive" and "guard" in run.potions:
        incoming = _incoming_damage(combat)
        if incoming >= run.hp * 0.4:
            game_state.apply_command(run, cmdlib.use_potion(run.potions.index("guard"), potion_id="guard"))
            return True
    return False


def _visit_event(run) -> None:
    """Pick the first affordable option instead of blindly pressing 1 (which can stall)."""
    from backend.domain import story as storylib

    event = storylib.EVENTS.get(run.pending.get("event_id") or "") or {"options": []}
    options = event.get("options") or []
    affordable = [index for index, option in enumerate(options) if storylib.affordable(option, run)]
    index = affordable[0] if affordable else max(0, len(options) - 1)
    game_state.apply_command(run, cmdlib.choose_option(index))


def play_run(mode: str, seed: int, policy: str, max_steps: int = 4000) -> dict:
    run = game_state.new_run(f"bot-{mode}-{seed}", mode, seed)
    steps = 0
    while steps < max_steps:
        steps += 1
        if run.screen == "combat":
            if _use_potion(run, policy):
                continue
            card = _pick_card(run, policy)
            if card is not None:
                game_state.apply_command(run, cmdlib.play_card(card.uid))
            else:
                game_state.apply_command(run, cmdlib.end_turn())
        elif run.screen in ("victory", "defeat"):
            break
        elif run.screen == "campfire":
            index = 0 if run.hp < run.max_hp * 0.6 else 1
            game_state.apply_command(run, cmdlib.choose_option(index))
            if run.screen == "campfire" and run.pending.get("campfire_stage") == "upgrade":
                game_state.apply_command(run, cmdlib.choose_option(0))
        elif run.screen == "reward":
            game_state.apply_command(run, cmdlib.choose_option(0))
        elif run.screen == "shop":
            _visit_shop(run, policy)
        elif run.screen == "event":
            _visit_event(run)
        else:
            game_state.apply_command(run, cmdlib.choose_option(0))
    return {
        "mode": mode,
        "seed": seed,
        "policy": policy,
        "screen": run.screen,
        "outcome": run.outcome,
        "floor": run.floor,
        "hp": run.hp,
        "steps": steps,
        "deck": len(run.deck),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Headless balance smoke run")
    parser.add_argument("--runs", type=int, default=50)
    parser.add_argument("--mode", default="classic")
    parser.add_argument("--policy", default="mixed")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--max-steps", type=int, default=4000)
    args = parser.parse_args(argv)

    policies = ["greedy", "defensive", "random"] if args.policy == "mixed" else [args.policy]
    results = []
    crashes = 0
    for mode in modes.names():
        if args.mode != "all" and mode != args.mode:
            continue
        # daily uses one fixed seed per day, so repeating it would just measure the same run
        runs_for_mode = 1 if mode == "daily" else args.runs
        for policy in policies:
            for index in range(runs_for_mode):
                seed = None if mode == "daily" else args.seed + index
                try:
                    results.append(play_run(mode, seed, policy, args.max_steps))
                except Exception as exc:  # noqa: BLE001 - a crash here is a real finding
                    crashes += 1
                    results.append({"mode": mode, "policy": policy, "seed": seed, "crash": f"{type(exc).__name__}: {exc}"})

    summary = {}
    for row in results:
        key = f"{row['mode']}/{row['policy']}"
        bucket = summary.setdefault(key, {"runs": 0, "wins": 0, "crashes": 0, "floors": [], "deck": []})
        bucket["runs"] += 1
        bucket["wins"] += 1 if row.get("outcome") == "victory" else 0
        bucket["crashes"] += 1 if "crash" in row else 0
        bucket["floors"].append(row.get("floor", 0))
        bucket["deck"].append(row.get("deck", 0))

    if args.json:
        print(json.dumps({"summary": summary, "crashes": crashes}, ensure_ascii=False, indent=1))
    else:
        for key in sorted(summary):
            bucket = summary[key]
            avg_floor = sum(bucket["floors"]) / max(1, len(bucket["floors"]))
            endless = key.startswith("endless")
            # endless has no victory state by design, so a 0% winrate would be a misleading metric
            rate_text = "     n/a" if endless else f"{100.0 * bucket['wins'] / max(1, bucket['runs']):5.1f}%"
            print(
                f"{key:24s} runs={bucket['runs']:4d} avg_floor={avg_floor:4.1f} "
                f"winrate={rate_text} crashes={bucket['crashes']}"
            )
        print(f"total crashes: {crashes}")
    return 0 if crashes == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
