"""Map / reward / campfire screens are all 'pick one of these' - one shape, one hint."""

from shared.contract import dto


def hint(state: dict) -> str:
    screen = state.get("screen")
    if screen == "map":
        return "选择前进路线"
    if screen == "reward":
        return "选择一张牌加入牌组，或跳过"
    if screen == "campfire":
        return "选择休息或锻造"
    if screen == "treasure":
        return "宝箱已打开"
    if screen == dto.SCREEN_VICTORY:
        return "通关！可以再来一局"
    if screen == dto.SCREEN_DEFEAT:
        return "你倒下了，可以再来一局"
    return ""


def sections(state: dict) -> dict:
    return {"choices": state.get("choices") or [], "screen": state.get("screen")}
