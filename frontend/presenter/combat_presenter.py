"""Combat screen specialisation: what the hand and the enemies look like to a view."""

from .base import enemy_views, hand_cards


def sections(state: dict) -> dict:
    combat = state.get("combat") or {}
    hand = hand_cards(combat)
    enemies = [enemy for enemy in enemy_views(combat) if enemy.alive]
    energy = combat.get("energy", 0)
    max_energy = combat.get("max_energy", 0)
    return {
        "hand": hand,
        "enemies": enemies,
        "energy_label": f"{energy}/{max_energy}",
        "block": combat.get("block", 0),
        "statuses": combat.get("statuses") or [],
        "piles": combat.get("piles") or {},
        "turn": combat.get("turn", 1),
        "phase": combat.get("phase", "player"),
    }


def target_prompt(state: dict, selected_card_index, target_index: int) -> str:
    combat = state.get("combat") or {}
    enemies = [enemy for enemy in combat.get("enemies") or [] if enemy.get("alive", True)]
    if not enemies:
        return ""
    hand = combat.get("hand") or []
    position = (selected_card_index or 1) - 1
    targeted = 0 <= position < len(hand) and hand[position].get("targeted")
    if not targeted:
        return ""
    target = enemies[max(1, min(target_index, len(enemies))) - 1]
    return f"目标：{target['name']}（t 切换目标）"
