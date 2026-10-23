"""Gesture frames -> intents. The mapper is real code; only the camera front-end is optional."""

from . import intents as intentlib

PINCH = "pinch"
POINT = "point"
PALM_PUSH = "palm_push"
THUMB_UP = "thumb_up"
WAVE_OFF = "wave_off"
SWIPE_LEFT = "swipe_left"
SWIPE_RIGHT = "swipe_right"
FIST = "fist"
FINGERS_1 = "fingers_1"
FINGERS_2 = "fingers_2"
FINGERS_3 = "fingers_3"

GESTURE_LABELS = {
    PINCH: "指向卡牌并捏合 -> 出牌",
    POINT: "手掌指向敌人 -> 选目标",
    PALM_PUSH: "双手外推 -> 结束回合",
    THUMB_UP: "竖拇指 -> 确认",
    WAVE_OFF: "摆手 -> 取消",
    SWIPE_LEFT: "向左挥 -> 上一页",
    SWIPE_RIGHT: "向右挥 -> 下一页",
    FIST: "握拳 -> 暂停",
    FINGERS_1: "竖 1 指 -> 选第 1 项",
    FINGERS_2: "竖 2 指 -> 选第 2 项",
    FINGERS_3: "竖 3 指 -> 选第 3 项",
}

CHOICE_FINGERS = {FINGERS_1: 1, FINGERS_2: 2, FINGERS_3: 3}


def map_frame(frame: dict):
    """One pose frame -> one intent, or None when the frame carries no command."""
    gesture = (frame or {}).get("gesture")
    confidence = float((frame or {}).get("confidence", 0.9))
    target = (frame or {}).get("target")
    if not gesture:
        return None
    meta = {"confidence": round(confidence, 2), "source": "gesture", "raw": gesture}
    if gesture == PINCH:
        return intentlib.Intent(intentlib.PLAY_CARD, {"ref": str(target or 1)}, **meta)
    if gesture == POINT:
        return intentlib.Intent(intentlib.SELECT_TARGET, {"target": str(target or 1)}, **meta)
    if gesture == PALM_PUSH:
        return intentlib.Intent(intentlib.END_TURN, {}, **meta)
    if gesture == THUMB_UP:
        return intentlib.Intent(intentlib.CONFIRM, {}, **meta)
    if gesture == WAVE_OFF:
        return intentlib.Intent(intentlib.CANCEL, {}, **meta)
    if gesture == FIST:
        return intentlib.Intent(intentlib.PAUSE, {}, **meta)
    if gesture == SWIPE_LEFT:
        return intentlib.Intent(intentlib.NAVIGATE, {"direction": "prev"}, **meta)
    if gesture == SWIPE_RIGHT:
        return intentlib.Intent(intentlib.NAVIGATE, {"direction": "next"}, **meta)
    if gesture in CHOICE_FINGERS:
        return intentlib.Intent(intentlib.CHOOSE_OPTION, {"index": CHOICE_FINGERS[gesture]}, **meta)
    return None
