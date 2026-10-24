"""The complete intent vocabulary. Adding a modality means mapping onto these eight."""

from dataclasses import dataclass, field

PLAY_CARD = "PlayCard"
SELECT_TARGET = "SelectTarget"
END_TURN = "EndTurn"
USE_POTION = "UsePotion"
CHOOSE_OPTION = "ChooseOption"
CONFIRM = "Confirm"
CANCEL = "Cancel"
NAVIGATE = "Navigate"
PAUSE = "Pause"

KINDS = (PLAY_CARD, SELECT_TARGET, END_TURN, USE_POTION, CHOOSE_OPTION, CONFIRM, CANCEL, NAVIGATE, PAUSE)

LOW_CONFIDENCE = 0.6


@dataclass
class Intent:
    kind: str
    payload: dict = field(default_factory=dict)
    confidence: float = 1.0
    source: str = "keyboard"
    raw: str = ""

    @property
    def needs_confirmation(self) -> bool:
        return self.confidence < LOW_CONFIDENCE

    def describe(self) -> str:
        detail = ""
        if self.kind == PLAY_CARD:
            detail = f" {self.payload.get('ref')}"
        elif self.kind == CHOOSE_OPTION:
            detail = f" #{self.payload.get('index')}"
        elif self.kind == SELECT_TARGET:
            detail = f" {self.payload.get('target')}"
        elif self.kind == NAVIGATE:
            detail = f" {self.payload.get('direction')}"
        return f"{self.kind}{detail}"


def play_card(ref, target=None, **meta) -> Intent:
    payload = {"ref": str(ref)}
    if target is not None:
        payload["target"] = target
    return Intent(PLAY_CARD, payload, **meta)


def select_target(target, **meta) -> Intent:
    return Intent(SELECT_TARGET, {"target": str(target)}, **meta)


def end_turn(**meta) -> Intent:
    return Intent(END_TURN, {}, **meta)


def use_potion(index, target=None, potion_id=None, **meta) -> Intent:
    payload = {"index": int(index)}
    if target is not None:
        payload["target"] = target
    if potion_id is not None:
        payload["potion_id"] = str(potion_id)
    return Intent(USE_POTION, payload, **meta)


def choose_option(index, **meta) -> Intent:
    return Intent(CHOOSE_OPTION, {"index": int(index)}, **meta)


def confirm(**meta) -> Intent:
    return Intent(CONFIRM, {}, **meta)


def cancel(**meta) -> Intent:
    return Intent(CANCEL, {}, **meta)


def navigate(direction: str, **meta) -> Intent:
    return Intent(NAVIGATE, {"direction": direction}, **meta)


def pause(**meta) -> Intent:
    return Intent(PAUSE, {}, **meta)


def validate(intent: Intent) -> Intent:
    if intent.kind not in KINDS:
        raise ValueError(f"unknown intent: {intent.kind}")
    return intent
