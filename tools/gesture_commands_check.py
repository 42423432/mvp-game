"""Check the discrete gesture command state machine with synthetic game snapshots."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from frontend.input import intents  # noqa: E402
from frontend.input.gesture_commands import GestureCommander  # noqa: E402


def frame(gesture):
    return {"gesture": gesture, "confidence": 0.92}


def check(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")
    print("ok  ", message)


combat = {
    "screen": "combat",
    "hand": [
        {"uid": 1, "name": "打击", "playable": True, "targeted": True},
        {"uid": 2, "name": "防御", "playable": True, "targeted": False},
        {"uid": 3, "name": "重击", "playable": True, "targeted": True},
        {"uid": 4, "name": "连击", "playable": True, "targeted": True},
        {"uid": 5, "name": "蓄力", "playable": False, "targeted": False},
    ],
    "enemies": [
        {"id": "e1", "name": "史莱姆", "alive": True},
        {"id": "e2", "name": "盗贼", "alive": True},
        {"id": "e3", "name": "弓手", "alive": True},
    ],
    "target": "e1",
    "potions": ["heal", "power", "shield"],
}

commander = GestureCommander()
commander.update(combat)

result = commander.handle(frame("fingers_3"))
check(result["state"]["selected_card"] == "重击", "fingers_3 selects the third card")
check(result["intent"] is None, "selection does not emit a command")

result = commander.handle(frame("swipe_right"))
check(result["state"]["target"] == "e2", "swipe_right cycles target to the next enemy")

result = commander.handle(frame("thumb_up"))
check(result["intent"] is not None and result["intent"].kind == intents.PLAY_CARD, "thumb_up plays the selected card")
check(result["intent"].payload == {"ref": "3", "target": "e2"}, "PlayCard carries hand position and target")

result = commander.handle(frame("fingers_2"))
check(result["state"]["selected_card"] == "防御", "fingers_2 selects the second card")
result = commander.handle(frame("thumb_up"))
check(result["intent"].kind == intents.PLAY_CARD and "target" not in result["intent"].payload,
      "non-targeted card plays without a target")

result = commander.handle(frame("wave_off"))
check(result["intent"].kind == intents.END_TURN, "wave_off ends the turn")

result = commander.handle(frame("fist"))
check(result["intent"].kind == intents.PAUSE, "fist pauses")

result = commander.handle(frame("fingers_1"))
result = commander.handle(frame("thumb_down"))
check(result["intent"].kind == intents.CANCEL, "thumb_down cancels")
check(result["state"]["selected_card"] is None, "cancel clears the selection")

result = commander.handle(frame("open_palm"))
check(result["state"]["potion_mode"] is True, "open palm enters potion mode")
result = commander.handle(frame("fingers_1"))
check(result["state"]["selected_potion"] == 0, "fingers_1 selects the first potion slot")
result = commander.handle(frame("thumb_up"))
check(result["intent"].kind == intents.USE_POTION, "thumb_up uses the potion")
check(result["intent"].payload["index"] == 0 and result["intent"].payload["potion_id"] == "heal",
      "UsePotion carries the slot and potion id")

commander.update({"screen": "reward", "hand": [], "enemies": [], "target": None, "potions": []})
result = commander.handle(frame("fingers_2"))
check(result["intent"].kind == intents.CHOOSE_OPTION and result["intent"].payload["index"] == 2,
      "outside combat fingers_2 chooses option 2")
result = commander.handle(frame("swipe_left"))
check(result["intent"].kind == intents.NAVIGATE and result["intent"].payload["direction"] == "prev",
      "outside combat swipe_left navigates back")
result = commander.handle(frame("thumb_up"))
check(result["intent"].kind == intents.CONFIRM, "outside combat thumb_up confirms")

print("\nOK: gesture command mapping behaves")
