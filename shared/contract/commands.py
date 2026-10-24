"""Command DTOs. Every input modality ends up producing one of these."""

from .errors import ContractError, ErrorCode

PLAY_CARD = "PlayCard"
END_TURN = "EndTurn"
USE_POTION = "UsePotion"
CHOOSE_OPTION = "ChooseOption"
RESTART = "Restart"

COMMAND_TYPES = (PLAY_CARD, END_TURN, USE_POTION, CHOOSE_OPTION, RESTART)


def play_card(card_uid: str, target_id=None) -> dict:
    return {"type": PLAY_CARD, "payload": {"card_uid": str(card_uid), "target_id": target_id}}


def end_turn() -> dict:
    return {"type": END_TURN, "payload": {}}


def use_potion(index: int, target_id=None, potion_id=None) -> dict:
    payload = {"index": int(index), "target_id": target_id}
    if potion_id is not None:
        payload["potion_id"] = str(potion_id)
    return {"type": USE_POTION, "payload": payload}


def choose_option(index: int) -> dict:
    return {"type": CHOOSE_OPTION, "payload": {"index": int(index)}}


def restart(seed=None) -> dict:
    return {"type": RESTART, "payload": {"seed": seed}}


def validate(cmd) -> dict:
    """Return the command unchanged or raise ContractError(BAD_REQUEST)."""
    if not isinstance(cmd, dict):
        raise ContractError(ErrorCode.BAD_REQUEST, "command must be an object")
    kind = cmd.get("type")
    if kind not in COMMAND_TYPES:
        raise ContractError(ErrorCode.BAD_REQUEST, f"unknown command type: {kind!r}")
    payload = cmd.get("payload") or {}
    if not isinstance(payload, dict):
        raise ContractError(ErrorCode.BAD_REQUEST, "payload must be an object")
    if kind == PLAY_CARD and not payload.get("card_uid"):
        raise ContractError(ErrorCode.BAD_REQUEST, "PlayCard requires card_uid")
    if kind == USE_POTION:
        index = payload.get("index")
        if not isinstance(index, int) or isinstance(index, bool) or index < 0:
            raise ContractError(ErrorCode.BAD_REQUEST, "UsePotion requires a non-negative integer index")
    if kind == CHOOSE_OPTION:
        index = payload.get("index")
        if not isinstance(index, int) or isinstance(index, bool):
            raise ContractError(ErrorCode.BAD_REQUEST, "ChooseOption requires integer index")
        if index < 0:
            raise ContractError(ErrorCode.BAD_REQUEST, "ChooseOption index must not be negative")
    return {"type": kind, "payload": payload}
