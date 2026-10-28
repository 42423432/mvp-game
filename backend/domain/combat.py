"""Combat rules. Pure functions over RunState: they mutate state and emit structured events."""

from . import cards as cardlib
from . import enemies as enemylib
from . import relics as reliclib
from .entities import (
    POISON,
    STUN,
    THORNS,
    STRENGTH,
    VULNERABLE,
    WEAK,
    CardInstance,
    CombatState,
    EnemyState,
    PlayerState,
    bump,
    decay,
)
from .events import (
    BLOCK_GAIN,
    CARD_PLAYED,
    COMBAT_START,
    COMBAT_WON,
    DAMAGE,
    DEFEAT,
    DRAW,
    ENERGY,
    ENEMY_DIED,
    ENEMY_TURN,
    HEAL,
    POISON as POISON_EVENT,
    STATUS,
    TURN_START,
    ev,
    invalid,
)

HAND_SIZE = 5
BASE_ENERGY = 3


def _outgoing(base: int, statuses: dict) -> int:
    amount = int(base) + int(statuses.get(STRENGTH, 0))
    if statuses.get(WEAK):
        amount = int(amount * 0.75)
    return max(0, amount)


def _incoming(amount: int, statuses: dict) -> int:
    if statuses.get(VULNERABLE):
        amount = int(amount * 1.5)
    return max(0, amount)


def expected_damage(base: int, attacker_statuses=None, target_statuses=None) -> int:
    """Damage a hit will actually deal after strength/weak/vulnerable - used for intent labels."""
    return _incoming(_outgoing(base, attacker_statuses or {}), target_statuses or {})


def _absorb(block: int, amount: int) -> tuple:
    absorbed = min(block, amount)
    return absorbed, amount - absorbed


def damage_player(run, base: int, events: list, source_statuses=None, source: str = "敌人", attacker=None) -> None:
    amount = _incoming(_outgoing(base, source_statuses or {}), run.combat.player.statuses)
    absorbed, loss = _absorb(run.combat.player.block, amount)
    run.combat.player.block -= absorbed
    before_hp = run.hp
    run.hp = max(0, before_hp - loss)
    # Only the life actually removed is counted: 3 HP taking 20 shows 3, not 20.
    run.add_stat("damage_taken", before_hp - run.hp)
    events.append(ev(DAMAGE, target="player", source=source, amount=amount, blocked=absorbed, hp_loss=before_hp - run.hp))

    thorns = int(run.combat.player.statuses.get(THORNS, 0))
    if attacker is not None and thorns > 0 and attacker.alive:
        amount = _incoming(thorns, attacker.statuses)
        absorbed, loss = _absorb(attacker.block, amount)
        attacker.block -= absorbed
        attacker_before = attacker.hp
        attacker.hp = max(0, attacker_before - loss)
        run.add_stat("damage_dealt", attacker_before - attacker.hp)
        events.append(ev(DAMAGE, target=attacker.eid, name=attacker.name, source="荆棘", amount=amount, blocked=absorbed, hp_loss=attacker_before - attacker.hp))
        if attacker.hp == 0:
            events.append(ev(ENEMY_DIED, target=attacker.eid, name=attacker.name))


def damage_enemy(run, enemy: EnemyState, base: int, events: list, attacker_statuses=None) -> None:
    if enemy is None or not enemy.alive:
        return
    statuses = run.combat.player.statuses if attacker_statuses is None else attacker_statuses
    amount = _incoming(_outgoing(base, statuses), enemy.statuses)
    absorbed, loss = _absorb(enemy.block, amount)
    enemy.block -= absorbed
    enemy_before = enemy.hp
    enemy.hp = max(0, enemy_before - loss)
    run.add_stat("damage_dealt", enemy_before - enemy.hp)
    events.append(ev(DAMAGE, target=enemy.eid, name=enemy.name, amount=amount, blocked=absorbed, hp_loss=enemy_before - enemy.hp))
    if enemy.hp == 0:
        events.append(ev(ENEMY_DIED, target=enemy.eid, name=enemy.name))


def gain_block(run, amount: int, events: list) -> None:
    run.combat.player.block += int(amount)
    events.append(ev(BLOCK_GAIN, target="player", amount=int(amount)))


def heal(run, amount: int, events: list) -> None:
    before = run.hp
    run.hp = min(run.max_hp, run.hp + int(amount))
    events.append(ev(HEAL, amount=run.hp - before))


def draw_cards(run, count: int, events: list) -> None:
    combat = run.combat
    drawn = 0
    for _ in range(int(count)):
        if not combat.draw:
            if not combat.discard:
                break
            combat.draw, combat.discard = combat.discard, []
            run.rng.shuffle(combat.draw, "reshuffle")
            events.append(ev("reshuffle", amount=len(combat.draw)))
        combat.hand.append(combat.draw.pop(0))
        drawn += 1
    if drawn:
        events.append(ev(DRAW, amount=drawn))


def _first_alive(combat):
    alive = combat.alive_enemies()
    return alive[0] if alive else None


def _resolve_target(combat, target_id):
    if target_id:
        enemy = combat.find_enemy(target_id)
        if enemy is not None and enemy.alive:
            return enemy
    return _first_alive(combat)


def set_intents(run, only=None) -> None:
    combat = run.combat
    targets = [only] if only is not None else combat.alive_enemies()
    for enemy in targets:
        pattern = enemy.pattern or [{"kind": enemylib.ATTACK, "value": 4}]
        enemy.intent = dict(pattern[enemy.pattern_index % len(pattern)])


def start_combat(run, enemy_ids: list, events: list) -> None:
    combat = CombatState()
    scale = run.hp_scale()
    for index, def_id in enumerate(enemy_ids):
        definition = enemylib.ENEMY_DEFS[def_id]
        low, high = definition["hp"]
        rolled = run.rng.randint(low, high, "enemy_hp")
        max_hp = max(1, int(round(rolled * scale)))
        pattern = [dict(item) for item in definition["patterns"]]
        combat.enemies.append(
            EnemyState(
                eid=f"e{index}",
                def_id=def_id,
                name=definition["name"],
                hp=max_hp,
                max_hp=max_hp,
                pattern=pattern,
            )
        )
    combat.draw = [card.copy() for card in run.deck]
    run.rng.shuffle(combat.draw, "open")
    combat.player = PlayerState(energy=BASE_ENERGY, max_energy=BASE_ENERGY)
    if reliclib.ANCHOR in run.relics:
        combat.player.block += 10
    if reliclib.LANTERN in run.relics:
        combat.player.energy += 1
    if reliclib.THORN_PIN in run.relics:
        for enemy in combat.enemies:
            bump(enemy.statuses, VULNERABLE, 1)
    run.combat = combat
    if reliclib.IRON_BOOTS in run.relics:
        bump(combat.player.statuses, STRENGTH, 3)
    if reliclib.VENOM_SAC in run.relics:
        for enemy in combat.enemies:
            bump(enemy.statuses, POISON, 2)
    set_intents(run)
    draw_cards(run, HAND_SIZE, events)
    events.append(ev(COMBAT_START, turn=1, enemies=[e.name for e in combat.enemies]))


def _apply_effects(run, card: CardInstance, target, effects: list, events: list) -> None:
    combat = run.combat
    for effect in effects:
        op = effect["op"]
        if op == cardlib.OP_DAMAGE:
            enemy = target if target is not None and target.alive else _first_alive(combat)
            if enemy is None:
                continue
            damage_enemy(run, enemy, effect["value"], events)
        elif op == cardlib.OP_DAMAGE_MULTI:
            for _ in range(int(effect.get("hits", 1))):
                enemy = target if target is not None and target.alive else _first_alive(combat)
                if enemy is None:
                    break
                damage_enemy(run, enemy, effect["value"], events)
        elif op == cardlib.OP_AOE:
            for enemy in combat.alive_enemies():
                damage_enemy(run, enemy, effect["value"], events)
        elif op == cardlib.OP_BLOCK:
            gain_block(run, effect["value"], events)
        elif op == cardlib.OP_DRAW:
            draw_cards(run, effect["value"], events)
        elif op == cardlib.OP_ENERGY:
            combat.player.energy += int(effect["value"])
            events.append(ev(ENERGY, amount=int(effect["value"])))
        elif op == cardlib.OP_STATUS_ENEMY:
            enemy = target if target is not None and target.alive else _first_alive(combat)
            if enemy is None:
                continue
            bump(enemy.statuses, effect["status"], effect["value"])
            events.append(ev(STATUS, target=enemy.eid, name=enemy.name, status=effect["status"], amount=int(effect["value"])))
        elif op == cardlib.OP_STATUS_ALL_ENEMIES:
            for enemy in combat.alive_enemies():
                bump(enemy.statuses, effect["status"], effect["value"])
            events.append(ev(STATUS, target="all", status=effect["status"], amount=int(effect["value"])))
        elif op == cardlib.OP_STATUS_SELF:
            bump(combat.player.statuses, effect["status"], effect["value"])
            events.append(ev(STATUS, target="player", status=effect["status"], amount=int(effect["value"])))
        elif op == cardlib.OP_POISON:
            enemy = target if target is not None and target.alive else _first_alive(combat)
            if enemy is None:
                continue
            bump(enemy.statuses, POISON, effect["value"])
            events.append(ev(STATUS, target=enemy.eid, name=enemy.name, status=POISON, amount=int(effect["value"])))
        elif op == cardlib.OP_SELF_DAMAGE:
            loss = min(int(effect["value"]), run.hp)
            run.hp -= loss
            run.add_stat("damage_taken", loss)
            events.append(ev(DAMAGE, target="player", source="自身", amount=int(effect["value"]), blocked=0, hp_loss=loss))
        elif op == cardlib.OP_HEAL:
            heal(run, effect["value"], events)
        elif op == cardlib.OP_DETONATE:
            enemy = target
            stacks = int(enemy.statuses.get(POISON, 0)) if enemy is not None and enemy.alive else 0
            if stacks > 0:
                enemy.statuses.pop(POISON, None)
                damage_enemy(run, enemy, stacks * int(effect.get("multiplier", 1)), events, {})
            events.append(ev("detonate", target=enemy.eid if enemy is not None else None, stacks=stacks))
        elif op == cardlib.OP_THORNS:
            bump(combat.player.statuses, THORNS, int(effect.get("value", 0)))
            events.append(ev(STATUS, target="player", status=THORNS, amount=int(effect.get("value", 0))))
        elif op == cardlib.OP_ENERGY_NEXT:
            combat.energy_next += int(effect.get("value", 0))
            events.append(ev("energy_next", amount=int(effect.get("value", 0))))
        elif op == cardlib.OP_STUN:
            if target is not None and target.alive:
                bump(target.statuses, STUN, int(effect.get("value", 1)))
                events.append(ev(STATUS, target=target.eid, name=target.name, status=STUN, amount=int(effect.get("value", 1))))
        elif op == cardlib.OP_DAMAGE_FROM_BLOCK:
            enemy = target if target is not None and target.alive else _first_alive(combat)
            if enemy is None:
                continue
            damage_enemy(run, enemy, combat.player.block, events)
        else:
            raise ValueError(f"unknown effect op: {op}")


def play_card(run, card_uid: str, target_id=None) -> list:
    events: list = []
    combat = run.combat
    if combat is None:
        return [invalid("当前没有战斗")]
    if combat.phase != "player":
        return [invalid("现在不是你的回合")]
    card = next((item for item in combat.hand if item.uid == str(card_uid)), None)
    if card is None:
        return [invalid("这张牌不在手牌中")]
    cost = cardlib.cost_of(card.card_id, card.upgraded)
    if cost > combat.player.energy:
        return [invalid(f"能量不足：需要 {cost} 点，剩余 {combat.player.energy} 点")]
    target = _resolve_target(combat, target_id)
    combat.player.energy -= cost
    combat.hand.remove(card)
    run.add_stat("cards_played")
    events.append(
        ev(
            CARD_PLAYED,
            card=card.card_id,
            name=cardlib.card_label(card),
            upgraded=card.upgraded,
            cost=cost,
            target=target.eid if target is not None else None,
        )
    )
    _apply_effects(run, card, target, cardlib.effects_of(card.card_id, card.upgraded), events)
    if cardlib.exhausts(card.card_id, card.upgraded):
        combat.exhaust.append(card)
        events.append(ev("exhaust", name=cardlib.card_label(card)))
    else:
        combat.discard.append(card)
    if run.hp <= 0:
        combat.phase = "lost"
        events.append(ev(DEFEAT))
    elif not combat.alive_enemies():
        combat.phase = "won"
        events.append(ev(COMBAT_WON))
    return events


def _enemy_act(run, enemy: EnemyState, events: list, intent=None) -> None:
    intent = (enemy.intent or {}) if intent is None else intent
    kind = intent.get("kind")
    if kind == enemylib.COMPOSITE:
        for sub in intent.get("actions") or []:
            if not enemy.alive:
                return
            _enemy_act(run, enemy, events, sub)
        return
    if kind == enemylib.HEAL:
        amount = int(intent.get("value", 0))
        before = enemy.hp
        enemy.hp = min(enemy.max_hp, enemy.hp + amount)
        events.append(ev("heal", target=enemy.eid, name=enemy.name, amount=enemy.hp - before))
        return
    if kind == enemylib.ATTACK:
        damage_player(run, intent.get("value", 0), events, enemy.statuses, enemy.name, attacker=enemy)
    elif kind == enemylib.ATTACK_MULTI:
        for _ in range(int(intent.get("hits", 1))):
            if not enemy.alive:
                break
            damage_player(run, intent.get("value", 0), events, enemy.statuses, enemy.name, attacker=enemy)
    elif kind == enemylib.BLOCK:
        enemy.block += int(intent.get("value", 0))
        events.append(ev(BLOCK_GAIN, target=enemy.eid, name=enemy.name, amount=int(intent.get("value", 0))))
    elif kind == enemylib.DEBUFF:
        status = intent.get("status", WEAK)
        bump(run.combat.player.statuses, status, intent.get("value", 1))
        events.append(ev(STATUS, target="player", status=status, amount=int(intent.get("value", 1))))
    elif kind == enemylib.BUFF:
        bump(enemy.statuses, STRENGTH, intent.get("value", 1))
        events.append(ev(STATUS, target=enemy.eid, name=enemy.name, status=STRENGTH, amount=int(intent.get("value", 1))))


def _tick_poison(run, entity, events: list, is_player: bool) -> None:
    amount = entity.statuses.get(POISON, 0)
    if amount <= 0:
        return
    if is_player:
        before = run.hp
        run.hp = max(0, run.hp - amount)
        run.add_stat("damage_taken", before - run.hp)
        events.append(ev(POISON_EVENT, target="player", amount=amount))
    else:
        before = entity.hp
        entity.hp = max(0, entity.hp - amount)
        run.add_stat("damage_dealt", before - entity.hp)
        events.append(ev(POISON_EVENT, target=entity.eid, name=entity.name, amount=amount))
        if entity.hp == 0:
            events.append(ev(ENEMY_DIED, target=entity.eid, name=entity.name))
    bump(entity.statuses, POISON, -1)


def end_turn(run) -> list:
    events: list = []
    combat = run.combat
    if combat is None:
        return [invalid("当前没有战斗")]
    if combat.phase != "player":
        return [invalid("现在不是你的回合")]
    run.add_stat("turns_played")
    combat.discard.extend(combat.hand)
    combat.hand.clear()
    events.append(ev(ENEMY_TURN, turn=combat.turn))
    for enemy in list(combat.enemies):
        if enemy.alive:
            _tick_poison(run, enemy, events, False)
    if not combat.alive_enemies():
        combat.phase = "won"
        events.append(ev(COMBAT_WON))
        return events
    for enemy in combat.alive_enemies():
        if int(enemy.statuses.get(STUN, 0)) > 0:
            bump(enemy.statuses, STUN, -1)
            enemy.pattern_index += 1
            set_intents(run, enemy)
            events.append(ev("stunned", target=enemy.eid, name=enemy.name))
            continue
        _enemy_act(run, enemy, events)
        enemy.pattern_index += 1
        set_intents(run, enemy)
        if run.hp <= 0:
            combat.phase = "lost"
            events.append(ev(DEFEAT))
            return events
    if not combat.alive_enemies():
        combat.phase = "won"
        events.append(ev(COMBAT_WON))
        return events
    _tick_poison(run, combat.player, events, True)
    if run.hp <= 0:
        combat.phase = "lost"
        events.append(ev(DEFEAT))
        return events
    decay(combat.player.statuses)
    for enemy in combat.alive_enemies():
        decay(enemy.statuses)
    if not combat.alive_enemies():
        combat.phase = "won"
        events.append(ev(COMBAT_WON))
        return events
    combat.turn += 1
    combat.player.block = 0
    combat.player.energy = combat.player.max_energy + int(combat.energy_next)
    combat.energy_next = 0
    if reliclib.BANDAGE in run.relics:
        gain_block(run, 3, events)
    if reliclib.HERB_POUCH in run.relics:
        heal(run, 2, events)
    draw_cards(run, HAND_SIZE, events)
    events.append(ev(TURN_START, turn=combat.turn))
    return events
