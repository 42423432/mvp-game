"""Shared presenter behaviour: events become log lines, DTOs become view models."""

from frontend.input import intents

from .view_models import ChoiceView, EnemyView, HandCard, LogLine

SCREEN_TITLES = {
    "combat": "战斗",
    "map": "路线选择",
    "reward": "战利品",
    "campfire": "篝火",
    "treasure": "宝箱",
    "shop": "商店",
    "relic_reward": "遗物抉择",
    "event": "遭遇",
    "victory": "通关",
    "defeat": "阵亡",
}

STATUS_TEXT = {"strength": "力量", "vulnerable": "易伤", "weak": "虚弱", "poison": "中毒"}


def statuses_text(statuses) -> str:
    if not statuses:
        return ""
    parts = []
    for item in statuses:
        label = item.get("label") or STATUS_TEXT.get(item.get("key"), item.get("key"))
        parts.append(f"{label}{item.get('amount')}")
    return " ".join(parts)


def hand_cards(combat: dict) -> list:
    cards = []
    for index, card in enumerate(combat.get("hand") or []):
        cards.append(
            HandCard(
                index=index + 1,
                uid=card["uid"],
                name=card["name"],
                cost=card["cost"],
                desc=card["desc"],
                kind={"attack": "攻击", "skill": "技能", "power": "能力"}.get(card.get("type"), card.get("type")),
                playable=bool(card.get("playable")),
                targeted=bool(card.get("targeted")),
                rarity=card.get("rarity", "starter"),
            )
        )
    return cards


def enemy_views(combat: dict) -> list:
    views = []
    for index, enemy in enumerate(combat.get("enemies") or []):
        intent = enemy.get("intent") or {}
        views.append(
            EnemyView(
                index=index + 1,
                eid=enemy["id"],
                name=enemy["name"],
                hp=enemy["hp"],
                max_hp=enemy["max_hp"],
                block=enemy.get("block", 0),
                intent=intent.get("label", "") if enemy.get("alive", True) else "已倒下",
                statuses=statuses_text(enemy.get("statuses")),
                alive=bool(enemy.get("alive", True)),
                def_id=enemy.get("def_id", ""),
            )
        )
    return views


def choice_views(state: dict) -> list:
    return [
        ChoiceView(
            index=choice["index"] + 1,
            label=choice["label"],
            detail=choice.get("detail", ""),
            enabled=bool(choice.get("enabled", True)),
            card=choice.get("card"),
            kind=choice.get("kind", ""),
        )
        for choice in state.get("choices") or []
    ]


def _name_of(event: dict, key: str = "name") -> str:
    return event.get(key) or event.get("target") or "目标"


def render_event(event: dict) -> list:
    """Turn one structured backend event into zero or more localised log lines."""
    kind = event.get("kind")
    if kind == "card_played":
        return [LogLine(f"打出 {event.get('name', event.get('card'))}", "good")]
    if kind == "damage":
        blocked = event.get("blocked") or 0
        loss = event.get("hp_loss") or 0
        suffix = f"（格挡 {blocked}）" if blocked else ""
        if event.get("target") == "player":
            return [LogLine(f"你受到 {loss} 点伤害{suffix}", "bad")]
        return [LogLine(f"{_name_of(event)} 受到 {loss} 点伤害{suffix}", "good")]
    if kind == "block_gain":
        if event.get("target") == "player":
            return [LogLine(f"获得 {event.get('amount')} 点格挡", "info")]
        return [LogLine(f"{_name_of(event)} 获得 {event.get('amount')} 点格挡", "info")]
    if kind == "status":
        label = STATUS_TEXT.get(event.get("status"), event.get("status"))
        whose = "你" if event.get("target") == "player" else ("全体敌人" if event.get("target") == "all" else _name_of(event))
        return [LogLine(f"{whose} 获得 {event.get('amount')} 层{label}", "info")]
    if kind == "poison":
        whose = "你" if event.get("target") == "player" else _name_of(event)
        return [LogLine(f"{whose} 中毒失去 {event.get('amount')} 点生命", "bad")]
    if kind == "heal":
        who = event.get("name")
        amount = event.get("amount")
        if who:
            return [LogLine(f"{who} 回复 {amount} 点生命", "enemy")]
        return [LogLine(f"回复 {amount} 点生命", "good")]
    if kind == "draw":
        return [LogLine(f"抽 {event.get('amount')} 张牌", "info")]
    if kind == "reshuffle":
        return [LogLine(f"废牌堆重新洗牌，抽牌堆 +{event.get('amount')} 张", "info")]
    if kind == "energy":
        return [LogLine(f"获得 {event.get('amount')} 点能量", "good")]
    if kind == "exhaust":
        return [LogLine(f"{event.get('name')} 被消耗", "info")]
    if kind == "enemy_died":
        return [LogLine(f"{_name_of(event)} 被击败！", "good")]
    if kind == "turn_start":
        return [LogLine(f"—— 第 {event.get('turn')} 回合 ——", "info")]
    if kind == "enemy_turn":
        return [LogLine("敌人行动…", "enemy")]
    if kind == "combat_start":
        return [LogLine("战斗开始：" + "、".join(event.get("enemies") or []), "enemy")]
    if kind == "combat_won":
        return [LogLine("战斗胜利", "good")]
    if kind == "defeat":
        return [LogLine("你倒下了…", "bad")]
    if kind == "gold":
        amount = int(event.get("amount") or 0)
        if amount < 0:
            return [LogLine(f"花费 {-amount} 金币", "info")]
        return [LogLine(f"获得 {amount} 金币", "good")]
    if kind == "relic":
        return [LogLine(f"获得遗物 {event.get('name')}：{event.get('desc')}", "good")]
    if kind == "reward":
        return [LogLine("选择一张牌加入牌组", "info")]
    if kind == "card_added":
        return [LogLine(f"{event.get('name')} 加入牌组", "good")]
    if kind == "skip_reward":
        return [LogLine("跳过奖励", "info")]
    if kind == "upgrade":
        return [LogLine(f"{event.get('name')} 升级成功", "good")]
    if kind == "potion_used":
        return [LogLine(f"使用 {event.get('name')}", "good")]
    if kind == "potion_gained":
        return [LogLine(f"获得药水：{event.get('name')}", "good")]
    if kind == "max_hp":
        return [LogLine(f"最大生命 {event.get('amount'):+d}", "bad")]
    if kind == "node_chosen":
        return [LogLine(f"进入节点：{event.get('node_kind')}", "info")]
    if kind == "floor_advance":
        return [LogLine(f"进入第 {event.get('floor')} 层", "info")]
    if kind == "invalid":
        return [LogLine(f"无效操作：{event.get('reason')}", "bad")]
    if kind == "restart":
        return [LogLine("重新开始", "info")]
    return []


def render_events(events: list, limit: int = 8) -> list:
    lines = []
    for event in events:
        lines.extend(render_event(event))
    return lines[-limit:]


class BasePresenter:
    """Holds the current state DTO and turns intents into commands. No rules, no tkinter."""

    def __init__(self, port, input_mode: str = "keyboard", log_limit: int = 8):
        self.port = port
        self.input_mode = input_mode
        self.log_limit = log_limit
        self.session_id = None
        self.state = None
        self.log = []
        self.pending = None
        self.last_intent = ""
        self.message = ""
        self.target_index = 1

    def _append_log(self, lines) -> None:
        self.log.extend(lines)
        self.log = self.log[-self.log_limit :]

    def _hud(self) -> dict:
        return {
            "input_mode": self.input_mode,
            "last_intent": self.last_intent,
            "message": self.message,
            "needs_confirm": self.pending.describe() if self.pending else "",
            "target": getattr(self, "target_index", 1),
        }

    def intent_to_command(self, intent) -> dict:
        """Map one semantic intent onto a contract command, or None for local intents."""
        from shared.contract import commands as cmdlib

        screen = (self.state or {}).get("screen")
        if intent.kind == intents.PLAY_CARD and screen == "combat":
            card_uid = self._resolve_card(intent.payload.get("ref"))
            target = intent.payload.get("target")
            if target is None and self._is_targeted(card_uid):
                target = self._resolve_target((self.state or {}).get("combat") or {})
            return cmdlib.play_card(card_uid, target)
        if intent.kind == intents.END_TURN and screen == "combat":
            return cmdlib.end_turn()
        if intent.kind == intents.USE_POTION and screen == "combat":
            combat_state = (self.state or {}).get("combat") or {}
            target = intent.payload.get("target") or self._resolve_target(combat_state)
            return cmdlib.use_potion(
                int(intent.payload.get("index", 1)) - 1, target, intent.payload.get("potion_id")
            )
        if intent.kind == intents.CHOOSE_OPTION:
            index = intent.payload.get("index")
            return cmdlib.choose_option(int(index) - 1)
        return None

    def _is_targeted(self, card_uid: str) -> bool:
        for card in ((self.state or {}).get("combat") or {}).get("hand") or []:
            if card.get("uid") == card_uid:
                return bool(card.get("targeted"))
        return False

    def _resolve_card(self, ref) -> str:
        hand = ((self.state or {}).get("combat") or {}).get("hand") or []
        text = str(ref or "")
        if text.isdigit():
            position = int(text) - 1
            return hand[position]["uid"] if 0 <= position < len(hand) else text
        return text

    def _resolve_target(self, combat: dict):
        enemies = [enemy for enemy in combat.get("enemies") or [] if enemy.get("alive", True)]
        if not enemies:
            return None
        position = max(1, min(self.target_index, len(enemies)))
        return enemies[position - 1]["id"]
