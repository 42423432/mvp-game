"""Chinese keyword grammar: transcript text -> intent.

The grammar never imports card content; it resolves names against the current view model,
so it keeps working when the backend adds cards.
"""

import re

from . import intents as intentlib

CN_NUMBERS = {
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}

HEDGE_WORDS = ("好像", "大概", "也许", "可能", "似乎")

PAUSE_WORDS = ("暂停", "退出", "不玩了")
CONFIRM_WORDS = ("确认", "确定", "是的", "对", "好")
CANCEL_WORDS = ("取消", "算了", "不要", "退回去")
END_TURN_WORDS = ("结束回合", "结束", "过了", "不要了")
PLAY_WORDS = ("出牌", "打出", "使用", "放")
CHOOSE_WORDS = ("选择", "选", "拿")
NEXT_WORDS = ("下一张", "下一页", "往后")
PREV_WORDS = ("上一张", "上一页", "往前")
TARGET_WORDS = ("打左边", "打右边", "左边的", "右边的", "第一个敌人", "第二个敌人", "第三个敌人")

ORDINALS = {"左": 1, "左边": 1, "第一个": 1, "第一": 1, "右": 2, "右边": 2, "第二个": 2, "第二": 2}


def _number(token: str):
    token = (token or "").strip()
    if not token:
        return None
    digits = re.search(r"\d+", token)
    if digits:
        return int(digits.group())
    for word, value in CN_NUMBERS.items():
        if word in token:
            return value
    return None


def _confidence(text: str, base: float) -> float:
    return round(base * 0.6, 2) if any(word in text for word in HEDGE_WORDS) else base


def _match_hand(text: str, context: dict):
    hand = (context or {}).get("hand") or []
    for card in hand:
        name = str(card.get("name") or "").replace("+", "")
        if name and name in text:
            return card.get("index")
    return None


def parse(text: str, context=None):
    """Return an Intent (possibly low confidence) or None when nothing matches."""
    context = context or {}
    raw = (text or "").strip()
    if not raw:
        return None
    compact = raw.replace(" ", "").replace("，", "").replace("。", "")

    def make(kind, payload=None, base=0.95):
        return intentlib.Intent(
            kind=kind,
            payload=payload or {},
            confidence=_confidence(compact, base),
            source="voice",
            raw=raw,
        )

    if any(word in compact for word in PAUSE_WORDS):
        return make(intentlib.PAUSE)
    if any(compact.startswith(word) or compact == word for word in CONFIRM_WORDS):
        return make(intentlib.CONFIRM, base=0.9)
    if any(word in compact for word in CANCEL_WORDS):
        return make(intentlib.CANCEL, base=0.9)
    if any(word in compact for word in END_TURN_WORDS):
        return make(intentlib.END_TURN)
    if any(word in compact for word in NEXT_WORDS):
        return make(intentlib.NAVIGATE, {"direction": "next"}, base=0.85)
    if any(word in compact for word in PREV_WORDS):
        return make(intentlib.NAVIGATE, {"direction": "prev"}, base=0.85)
    for word in TARGET_WORDS:
        if word in compact:
            index = ORDINALS.get(word) or ORDINALS.get(word.strip("的打"))
            if index:
                return make(intentlib.SELECT_TARGET, {"target": index}, base=0.8)
    if any(word in compact for word in CHOOSE_WORDS):
        index = _number(compact)
        if index:
            return make(intentlib.CHOOSE_OPTION, {"index": index}, base=0.9)
    if any(compact.startswith(word) for word in PLAY_WORDS) or _match_hand(compact, context):
        index = _number(compact)
        if index is None:
            index = _match_hand(compact, context)
        if index is not None:
            base = 0.95 if any(compact.startswith(word) for word in PLAY_WORDS) else 0.75
            return make(intentlib.PLAY_CARD, {"ref": str(index)}, base=base)
    index = _number(compact)
    if index is not None and (context.get("screen") == "combat"):
        return make(intentlib.PLAY_CARD, {"ref": str(index)}, base=0.65)
    if index is not None:
        return make(intentlib.CHOOSE_OPTION, {"index": index}, base=0.65)
    return None
