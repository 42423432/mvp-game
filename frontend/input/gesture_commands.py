"""Discrete gesture commands for the game (no pointer).

The scheme is a remote control: digits select, swipes cycle, thumbs-up confirms. The commander
keeps a small selection state (selected card, target, potion mode) so a confirm can build a real
PlayCard / UsePotion intent. It is deliberately independent of the web/pygame views: feed it a
snapshot, feed it gesture frames, get intents + the state the HUD should show.
"""

from . import intents as intentlib

COMBAT = "combat"
CHOICE_SCREENS = {"reward", "shop", "event", "map"}

FINGERS = {
    "fingers_1": 1,
    "fingers_2": 2,
    "fingers_3": 3,
    "fingers_4": 4,
    "fingers_5": 5,
}


def _uid(card):
    return card.get("uid") if isinstance(card, dict) else card


def _alive(enemy):
    return bool(enemy.get("alive", True)) if isinstance(enemy, dict) else True


def _enemy_id(enemy):
    return enemy.get("id") if isinstance(enemy, dict) else enemy


def _potion_id(potion):
    return potion.get("id") if isinstance(potion, dict) else potion


class GestureCommander:
    def __init__(self):
        self.screen = "menu"
        self.hand = []
        self.enemies = []
        self.potions = []
        self.target = None
        self.selected_card = None  # uid
        self.selected_potion = None  # index
        self.potion_mode = False

    # ---------------- snapshot ----------------
    def update(self, snapshot):
        snapshot = snapshot or {}
        self.screen = snapshot.get("screen") or "menu"
        self.hand = list(snapshot.get("hand") or [])
        self.enemies = list(snapshot.get("enemies") or [])
        self.potions = list(snapshot.get("potions") or [])
        incoming_target = snapshot.get("target")

        if self.selected_card not in [_uid(card) for card in self.hand]:
            self.selected_card = None
        if self.selected_potion is not None and not 0 <= self.selected_potion < len(self.potions):
            self.selected_potion = None
        if not self.potions:
            self.potion_mode = False
            self.selected_potion = None

        alive = [_enemy_id(enemy) for enemy in self.enemies if _alive(enemy)]
        if not alive:
            self.target = None
        elif self.target not in alive:
            self.target = incoming_target if incoming_target in alive else alive[0]

    # ---------------- helpers ----------------
    def _card(self):
        for card in self.hand:
            if _uid(card) == self.selected_card:
                return card
        return None

    def _card_position(self):
        for position, card in enumerate(self.hand):
            if _uid(card) == self.selected_card:
                return position + 1
        return None

    def _target_name(self):
        for enemy in self.enemies:
            if _enemy_id(enemy) == self.target:
                return enemy.get("name", str(self.target)) if isinstance(enemy, dict) else str(enemy)
        return str(self.target) if self.target is not None else None

    def _cycle_target(self, step):
        alive = [_enemy_id(enemy) for enemy in self.enemies if _alive(enemy)]
        if not alive:
            return
        if self.target not in alive:
            self.target = alive[0]
            return
        index = (alive.index(self.target) + step) % len(alive)
        self.target = alive[index]

    def _cycle_potion(self, step):
        if not self.potions:
            return
        current = self.selected_potion if self.selected_potion is not None else 0
        self.selected_potion = (current + step) % len(self.potions)

    def state(self):
        card = self._card()
        return {
            "screen": self.screen,
            "selected_card": (card.get("name") if isinstance(card, dict) else None) if card else None,
            "selected_card_position": self._card_position(),
            "target": self.target,
            "target_name": self._target_name(),
            "potion_mode": self.potion_mode,
            "selected_potion": self.selected_potion,
        }

    # ---------------- mapping ----------------
    def handle(self, frame):
        gesture = (frame or {}).get("gesture")
        confidence = float((frame or {}).get("confidence", 0.9))
        meta = {"confidence": confidence, "source": "gesture", "raw": gesture or ""}
        note = ""
        intent = None

        if gesture:
            if self.screen == COMBAT:
                intent, note = self._combat(gesture, meta)
            else:
                intent, note = self._outside(gesture, meta)

        return {"intent": intent, "state": self.state(), "note": note}

    def _combat(self, gesture, meta):
        if gesture in FINGERS:
            number = FINGERS[gesture]
            if self.potion_mode:
                if number <= len(self.potions):
                    self.selected_potion = number - 1
                    return None, f"药水槽 {number}"
                return None, f"药水只有 {len(self.potions)} 个"
            if number <= len(self.hand):
                self.selected_card = _uid(self.hand[number - 1])
                name = self.hand[number - 1].get("name", f"第{number}张") if isinstance(self.hand[number - 1], dict) else f"第{number}张"
                return None, f"选中 {name}"
            return None, f"手牌只有 {len(self.hand)} 张"

        if gesture in ("swipe_left", "swipe_right"):
            step = -1 if gesture == "swipe_left" else 1
            if self.potion_mode:
                self._cycle_potion(step)
                return None, f"药水槽 {self.selected_potion + 1 if self.selected_potion is not None else '?'}"
            self._cycle_target(step)
            return None, f"目标：{self._target_name()}"

        if gesture in ("thumb_up", "pinch"):
            return self._confirm(meta)

        if gesture == "open_palm":
            if not self.potions:
                return None, "没有药水"
            self.potion_mode = not self.potion_mode
            self.selected_potion = None
            return None, "药水模式开" if self.potion_mode else "药水模式关"

        if gesture in ("wave_off", "palm_push"):
            return intentlib.end_turn(**meta), "结束回合"

        if gesture == "fist":
            return intentlib.pause(**meta), "暂停"

        if gesture == "thumb_down":
            self.selected_card = None
            self.selected_potion = None
            self.potion_mode = False
            return intentlib.cancel(**meta), "取消选择"

        return None, f"{gesture} 在战斗中未绑定"

    def _confirm(self, meta):
        if not self.potion_mode:
            card = self._card()
            if card is None:
                return None, "先竖手指选一张牌"
            if isinstance(card, dict) and card.get("playable") is False:
                return None, "这张牌现在打不出"
            position = self._card_position()
            targeted = bool(card.get("targeted", False)) if isinstance(card, dict) else False
            target = self.target if targeted else None
            if targeted and target is None:
                return None, "先左右滑选目标"
            self.selected_card = None
            return intentlib.play_card(position, target, **meta), "出牌"
        if self.selected_potion is None:
            return None, "先竖手指选药水槽"
        potion = self.potions[self.selected_potion]
        target = self.target
        index = self.selected_potion
        self.potion_mode = False
        self.selected_potion = None
        return intentlib.use_potion(index, target, _potion_id(potion), **meta), "用药水"

    def _outside(self, gesture, meta):
        if gesture in FINGERS and self.screen in CHOICE_SCREENS:
            return intentlib.choose_option(FINGERS[gesture], **meta), f"选择第 {FINGERS[gesture]} 项"
        if gesture == "thumb_up":
            return intentlib.confirm(**meta), "确认"
        if gesture == "thumb_down":
            return intentlib.cancel(**meta), "取消/返回"
        if gesture in ("swipe_left", "swipe_right"):
            direction = "prev" if gesture == "swipe_left" else "next"
            return intentlib.navigate(direction, **meta), f"翻页 {direction}"
        if gesture in ("wave_off", "palm_push"):
            return intentlib.end_turn(**meta), "离开/继续"
        if gesture == "fist":
            return intentlib.pause(**meta), "暂停"
        return None, f"{gesture} 在这里未绑定"
