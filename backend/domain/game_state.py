"""Command dispatch and screen transitions. The only entry point the service layer uses."""

from shared.contract import commands as cmdlib
from shared.contract.errors import ContractError, ErrorCode

from . import cards as cardlib
from . import mapgen
from . import modes as modelib
from . import relics as reliclib
from . import potions as potionlib
from . import shop as shoplib
from . import story as storylib
from .combat import heal, start_combat
from .entities import CardInstance, bump
from .events import COMBAT_WON, DEFEAT, FLOOR_ADVANCE, GOLD, MAX_HP, RELIC, REWARD, UPGRADE, ev, invalid
from .run_state import START_GOLD, START_HP, RunState, meta_bonus

REST_FRACTION = 0.3
GOLD_BY_KIND = {mapgen.BATTLE: 15, mapgen.ELITE: 30, mapgen.BOSS: 60}


def new_run(session_id: str, mode: str = modelib.DEFAULT_MODE, seed=None, level=1) -> RunState:
    try:
        config = modelib.config_for(mode)
    except KeyError as exc:
        raise ContractError(ErrorCode.BAD_REQUEST, str(exc)) from exc
    seed_value = modelib.resolve_seed(mode, seed)
    bonus = meta_bonus(level)
    try:
        meta_level = int(level)
    except (TypeError, ValueError):
        meta_level = 1
    meta_level = max(1, min(99, meta_level))
    run = RunState(
        session_id=session_id,
        mode=mode,
        seed=seed_value,
        floor=1,
        floors_total=config.floors_total,
        hp=START_HP + bonus["max_hp"],
        max_hp=START_HP + bonus["max_hp"],
        gold=START_GOLD + bonus["gold"],
        meta_level=meta_level,
        rng=None,
    )
    from .rng import Rng

    run.rng = Rng(seed_value)
    run.deck = [CardInstance(run.next_uid(), card_id) for card_id in cardlib.STARTER_DECK]
    run.relics = [reliclib.STARTER_RELIC]
    run.potions = [potionlib.random_id(run.rng, "start_potion")]
    _enter_map(run, [])
    return run


def _enter_map(run, events: list) -> None:
    config = run.config
    if run.floor > run.floors_total:
        run.screen = "victory"
        run.outcome = "victory"
        run.pending = {}
        return
    run.screen = "map"
    run.combat = None
    run.pending = {"nodes": mapgen.node_choices(run, run.floor, config.node_choices)}


def _advance_floor(run, events: list) -> None:
    run.floor += 1
    events.append(ev(FLOOR_ADVANCE, floor=run.floor, floors_total=run.floors_total))
    _enter_map(run, events)


def _grant_relic(run, events: list) -> None:
    pool = [relic for relic in reliclib.RELIC_POOL if relic not in run.relics]
    if not pool:
        run.gold += 25
        run.add_stat("gold_earned", 25)
        events.append(ev(GOLD, amount=25))
        return
    picked = run.rng.choice(pool, "relic")
    run.relics.append(picked)
    events.append(ev(RELIC, relic=picked, name=reliclib.relic_name(picked), desc=reliclib.relic_desc(picked)))
    if picked == reliclib.LEATHER_ARMOR:
        run.max_hp += 10
        heal(run, 10, events)


def _reward_cards(run) -> list:
    config = run.config
    pool = cardlib.reward_pool(run.floor, lambda: run.rng.randint(1, 100, "rarity") / 100.0)
    picked = []
    for _ in range(config.reward_cards):
        candidates = [card_id for card_id in pool if card_id not in picked]
        if not candidates:
            break
        picked.append(run.rng.choice(candidates, "reward"))
    return picked


def _relic_options(run, count: int = 3) -> list:
    pool = [relic for relic in reliclib.RELIC_POOL if relic not in run.relics]
    if len(pool) < 2:
        return []
    return run.rng.sample(pool, min(count, len(pool)), "relic_choice")


def _finish_combat(run, events: list) -> None:
    combat = run.combat
    kind = run.pending.get("combat_kind", mapgen.BATTLE)
    gold = GOLD_BY_KIND.get(kind, 15)
    if reliclib.GREEDY_JAR in run.relics:
        gold += 10
    run.gold += gold
    run.add_stat("gold_earned", gold)
    events.append(ev(GOLD, amount=gold))
    if reliclib.BURNING_BLOOD in run.relics:
        heal(run, 6, events)
    boss_fight = kind == mapgen.BOSS and not run.config.endless
    if boss_fight:
        pass  # a drop after the last fight can never be used
    elif len(run.potions) < potionlib.MAX_SLOTS and run.rng.randint(1, 100, "potion_drop") <= 10:
        dropped = potionlib.random_id(run.rng, "drop_potion")
        run.potions.append(dropped)
        events.append(ev("potion_gained", name=potionlib.name_of(dropped)))
    run.combat = None
    if kind == mapgen.ELITE:
        run.add_stat("elites_killed")
        options = _relic_options(run)
        if options:
            run.pending = {"relic_choices": options}
            run.screen = "relic_reward"
            return
        _grant_relic(run, events)
    if kind == mapgen.BOSS:
        if run.config.endless:
            run.floors_total += run.config.boss_every
            run.pending = {"reward_cards": _reward_cards(run)}
            events.append(ev(REWARD, cards=run.pending["reward_cards"]))
            run.screen = "reward"
            return
        run.screen = "victory"
        run.outcome = "victory"
        run.pending = {}
        return
    run.pending = {"reward_cards": _reward_cards(run)}
    events.append(ev(REWARD, cards=run.pending["reward_cards"]))
    run.screen = "reward"


def _post_action(run, events: list) -> None:
    combat = run.combat
    if combat is None:
        return
    if combat.phase == "lost":
        run.screen = "defeat"
        run.outcome = "defeat"
        run.combat = None
        run.pending = {}
        return
    if combat.phase == "won":
        _finish_combat(run, events)


def _choose_node(run, index: int, events: list) -> None:
    nodes = run.pending.get("nodes") or []
    if index < 0 or index >= len(nodes):
        events.append(invalid("没有这个选项"))
        return
    node = nodes[index]
    kind = node["kind"]
    events.append(ev("node_chosen", node_kind=kind, floor=node.get("floor", run.floor)))
    if kind == mapgen.CAMPFIRE:
        run.screen = "campfire"
        run.pending = {"campfire_stage": "menu"}
        return
    if kind == mapgen.TREASURE:
        _grant_relic(run, events)
        _advance_floor(run, events)
        return
    if kind == mapgen.SHOP:
        run.screen = "shop"
        run.pending = {"shop": shoplib.build(run)}
        return
    if kind == mapgen.EVENT:
        run.screen = "event"
        run.pending = {"event_id": run.rng.choice(storylib.pool_for_floor(run.floor), "event")}
        return
    run.pending = {"combat_kind": kind, "node": node}
    run.screen = "combat"
    start_combat(run, mapgen.encounter_for(run, kind, run.floor), events)
    if run.combat.phase == "won":
        _post_action(run, events)


def _choose_reward(run, index: int, events: list) -> None:
    cards = run.pending.get("reward_cards") or []
    if index < 0:
        events.append(invalid("没有这个选项"))
        return
    if index < len(cards):
        card_id = cards[index]
        card = CardInstance(run.next_uid(), card_id)
        run.deck.append(card)
        events.append(ev("card_added", card=card_id, name=cardlib.card_name(card_id)))
        _advance_floor(run, events)
        return
    if index == len(cards):
        events.append(ev("skip_reward"))
        _advance_floor(run, events)
        return
    events.append(invalid("没有这个选项"))


def _use_potion(run, index: int, target_id, events: list, potion_id=None) -> None:
    if run.combat is None or run.screen != "combat" or run.combat.phase != "player":
        events.append(invalid("只能在你的回合使用药水"))
        return
    if index < 0 or index >= len(run.potions):
        events.append(invalid("没有这瓶药水"))
        return
    if potion_id is not None and run.potions[index] != potion_id:
        events.append(invalid("这瓶药水已经变了，请刷新"))
        return
    if not potionlib.is_known(run.potions[index]):
        events.append(invalid("未知药水"))
        return
    potion_id = run.potions.pop(index)
    run.add_stat("potions_used")
    events.append(ev("potion_used", potion=potion_id, name=potionlib.name_of(potion_id)))
    potionlib.apply(run, potion_id, target_id, events)


def _apply_story_effects(run, effects: list, events: list) -> None:
    for effect in effects:
        op = effect.get("op")
        value = int(effect.get("value", 0))
        if op == storylib.OP_LOSE_HP:
            # the price is checked up front by story.affordable, so it is paid in full here
            before = run.hp
            run.hp = max(1, run.hp - value)
            run.add_stat("damage_taken", before - run.hp)
            events.append(ev("damage", target="player", source="遭遇", amount=value, blocked=0, hp_loss=before - run.hp))
        elif op == storylib.OP_HEAL:
            heal(run, value, events)
        elif op == storylib.OP_LOSE_MAX_HP:
            run.max_hp = max(1, run.max_hp - value)
            run.hp = min(run.hp, run.max_hp)
            events.append(ev(MAX_HP, amount=-value))
        elif op == storylib.OP_GAIN_GOLD:
            run.gold += value
            run.add_stat("gold_earned", value)
            events.append(ev(GOLD, amount=value))
        elif op == storylib.OP_LOSE_GOLD:
            spent = min(value, run.gold)
            run.gold -= spent
            events.append(ev(GOLD, amount=-spent))
        elif op == storylib.OP_GRANT_CARD:
            rarity = effect.get("rarity", cardlib.RARE)
            pool = [
                card_id for card_id, definition in cardlib.CARD_DEFS.items()
                if definition["rarity"] == rarity and int(definition.get("unlock_floor", 0)) <= run.floor
            ]
            if not pool:
                # never hand out a card that this floor has not unlocked yet: step the rarity down
                for fallback_rarity in (cardlib.UNCOMMON, cardlib.COMMON):
                    pool = [
                        card_id for card_id, definition in cardlib.CARD_DEFS.items()
                        if definition["rarity"] == fallback_rarity
                        and int(definition.get("unlock_floor", 0)) <= run.floor
                    ]
                    if pool:
                        break
            if pool:
                picked = run.rng.choice(sorted(pool), "story_card")
                run.deck.append(CardInstance(run.next_uid(), picked))
                events.append(ev("card_added", card=picked, name=cardlib.card_name(picked)))
        elif op == storylib.OP_GRANT_RELIC:
            _grant_relic(run, events)
        elif op == storylib.OP_UPGRADE_RANDOM:
            upgradable = [card for card in run.deck if not card.upgraded]
            if upgradable:
                card = run.rng.choice(upgradable, "story_upgrade")
                card.upgraded = True
                events.append(ev(UPGRADE, card=card.card_id, name=cardlib.card_name(card.card_id)))


def _choose_event(run, index: int, events: list) -> None:
    event = storylib.EVENTS.get(run.pending.get("event_id") or "") or {"options": []}
    options = event.get("options") or []
    if index < 0 or index >= len(options):
        events.append(invalid("没有这个选项"))
        return
    option = options[index]
    if not storylib.affordable(option, run):
        events.append(invalid("代价不足，无法选择"))
        return
    _apply_story_effects(run, option.get("effects") or [], events)
    _advance_floor(run, events)


def _choose_relic_reward(run, index: int, events: list) -> None:
    options = run.pending.get("relic_choices") or []
    if index < 0 or index > len(options):
        events.append(invalid("没有这个选项"))
        return
    if index < len(options):
        picked = options[index]
        if picked in run.relics:
            events.append(invalid("已经拥有这个遗物"))
            return
        run.relics.append(picked)
        events.append(ev(RELIC, relic=picked, name=reliclib.relic_name(picked), desc=reliclib.relic_desc(picked)))
        if picked == reliclib.LEATHER_ARMOR:
            run.max_hp += 10
            heal(run, 10, events)
    else:
        events.append(ev("skip_relic"))
    run.pending = {"reward_cards": _reward_cards(run)}
    events.append(ev(REWARD, cards=run.pending["reward_cards"]))
    run.screen = "reward"


def _choose_shop(run, index: int, events: list) -> None:
    shop = run.pending.get("shop") or {}
    items = shoplib.offers(shop, run.gold, run.deck, run.potions)
    if index < 0 or index >= len(items):
        events.append(invalid("没有这个选项"))
        return
    item = items[index]
    slot = item["slot"]
    if slot != "leave" and slot != "cancel" and not item["enabled"]:
        events.append(invalid("金币不足"))
        return
    if slot == "card":
        run.gold -= item["price"]
        run.deck.append(CardInstance(run.next_uid(), item["card"]))
        shop["cards"] = [card_id for card_id in shop.get("cards", []) if card_id != item["card"]]
        events.append(ev("card_added", card=item["card"], name=cardlib.card_name(item["card"])))
        events.append(ev(GOLD, amount=-item["price"]))
        return
    if slot == "relic":
        run.gold -= item["price"]
        run.relics.append(item["relic"])
        if item["relic"] == reliclib.LEATHER_ARMOR:
            run.max_hp += 10
            heal(run, 10, events)
        shop["relic"] = None
        events.append(
            ev(
                RELIC,
                relic=item["relic"],
                name=reliclib.relic_name(item["relic"]),
                desc=reliclib.relic_desc(item["relic"]),
            )
        )
        events.append(ev(GOLD, amount=-item["price"]))
        return
    if slot == "potion":
        if len(run.potions) >= potionlib.MAX_SLOTS:
            events.append(invalid("药水槽已满"))
            return
        run.gold -= item["price"]
        run.potions.append(item["potion"])
        shop["potion"] = None
        events.append(ev("potion_gained", name=potionlib.name_of(item["potion"])))
        events.append(ev(GOLD, amount=-item["price"]))
        return
    if slot == "remove":
        shop["stage"] = "remove"
        return
    if slot == "cancel":
        shop["stage"] = "menu"
        return
    if slot == "remove_card":
        run.gold -= shoplib.REMOVE_PRICE
        run.deck = [card for card in run.deck if card.uid != item["uid"]]
        shop["removed"] = True
        shop["stage"] = "menu"
        events.append(ev("card_removed", name=item["label"]))
        events.append(ev(GOLD, amount=-shoplib.REMOVE_PRICE))
        return
    if slot == "leave":
        _advance_floor(run, events)


def _choose_campfire(run, index: int, events: list) -> None:
    stage = run.pending.get("campfire_stage", "menu")
    if stage == "menu":
        if index == 0:
            amount = max(1, int(run.max_hp * REST_FRACTION))
            heal(run, amount, events)
            _advance_floor(run, events)
            return
        if index == 1:
            run.pending = {"campfire_stage": "upgrade"}
            return
        events.append(invalid("没有这个选项"))
        return
    upgradable = [card for card in run.deck if not card.upgraded]
    if index < 0 or index >= len(upgradable):
        events.append(invalid("没有这张可升级的牌"))
        return
    card = upgradable[index]
    card.upgraded = True
    events.append(ev(UPGRADE, card=card.card_id, name=cardlib.card_name(card.card_id)))
    _advance_floor(run, events)


def _choose_treasure(run, index: int, events: list) -> None:
    _advance_floor(run, events)


def apply_command(run: RunState, command: dict) -> list:
    command = cmdlib.validate(command)
    kind = command["type"]
    payload = command["payload"]
    events: list = []
    if kind == cmdlib.PLAY_CARD:
        from . import combat as combatus

        events = combatus.play_card(run, payload["card_uid"], payload.get("target_id"))
    elif kind == cmdlib.USE_POTION:
        _use_potion(run, payload.get("index", -1), payload.get("target_id"), events, payload.get("potion_id"))
    elif kind == cmdlib.END_TURN:
        from . import combat as combatus

        events = combatus.end_turn(run)
    elif kind == cmdlib.CHOOSE_OPTION:
        index = payload["index"]
        if run.screen == "map":
            _choose_node(run, index, events)
        elif run.screen == "reward":
            _choose_reward(run, index, events)
        elif run.screen == "campfire":
            _choose_campfire(run, index, events)
        elif run.screen == "shop":
            _choose_shop(run, index, events)
        elif run.screen == "relic_reward":
            _choose_relic_reward(run, index, events)
        elif run.screen == "event":
            _choose_event(run, index, events)
        elif run.screen == "treasure":
            _choose_treasure(run, index, events)
        elif run.screen in ("victory", "defeat"):
            events.append(invalid("这一局已经结束，请重开"))
        else:
            events.append(invalid(f"当前界面（{run.screen}）不接受选择"))
    elif kind == cmdlib.RESTART:
        raise ContractError(ErrorCode.BAD_REQUEST, "Restart is handled by the session service")
    else:
        events.append(invalid(f"未知命令：{kind}"))
    _post_action(run, events)
    run.record(events)
    return events
