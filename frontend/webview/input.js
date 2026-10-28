// The only place that turns a user gesture into an intent.
//
// Mirrors frontend/input/intents.py: state-changing views never call the store directly, they
// emit one of these. Window-level affordances (open the deck drawer, close an overlay) are
// plain store calls, not commands. Adding a modality (gamepad, voice) means mapping onto the
// same vocabulary.

export const KIND = {
  PLAY_CARD: "PlayCard",
  SELECT_TARGET: "SelectTarget",
  END_TURN: "EndTurn",
  USE_POTION: "UsePotion",
  CHOOSE_OPTION: "ChooseOption",
  CONFIRM: "Confirm",
  CANCEL: "Cancel",
  NAVIGATE: "Navigate",
  PAUSE: "Pause",
};

const intent = (kind, payload = {}) => ({ kind, payload, source: "web" });

export const input = {
  playCard: (ref, target = null) => intent(KIND.PLAY_CARD, target ? { ref, target } : { ref }),
  selectTarget: (target) => intent(KIND.SELECT_TARGET, { target }),
  endTurn: () => intent(KIND.END_TURN),
  usePotion: (index, target = null) => intent(KIND.USE_POTION, target ? { index, target } : { index }),
  chooseOption: (index) => intent(KIND.CHOOSE_OPTION, { index }),
  confirm: () => intent(KIND.CONFIRM),
  cancel: () => intent(KIND.CANCEL),
  navigate: (direction) => intent(KIND.NAVIGATE, { direction }),
  pause: () => intent(KIND.PAUSE),
};

// Key map kept in step with frontend/input/keyboard.py.
export function intentFromKey(key, view) {
  const lower = key.toLowerCase();
  if (lower === "e") return input.endTurn();
  if (lower === "t") return input.navigate("target");
  if (lower === "y") return input.confirm();
  if (lower === "c") return input.cancel();
  if (lower === "q" || lower === "escape") return input.pause();
  if (lower === "arrowup") return input.navigate("up");
  if (lower === "arrowdown") return input.navigate("down");

  const digit = Number(key);
  if (Number.isInteger(digit) && digit >= 1 && digit <= 9) {
    if (view && view.screen === "combat") {
      const card = (view.hand || [])[digit - 1];
      if (card) return input.playCard(card.uid);
    }
    const choice = (view && view.choices ? view.choices : [])[digit - 1];
    if (choice && choice.enabled !== false) return input.chooseOption(choice.index);
  }
  return null;
}
