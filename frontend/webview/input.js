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
  usePotion: (index, target = null, potionId = null) => intent(KIND.USE_POTION,
    { index, ...(target ? { target } : {}), ...(potionId ? { potion_id: potionId } : {}) }),
  chooseOption: (index) => intent(KIND.CHOOSE_OPTION, { index }),
  confirm: () => intent(KIND.CONFIRM),
  cancel: () => intent(KIND.CANCEL),
  navigate: (direction) => intent(KIND.NAVIGATE, { direction }),
  pause: () => intent(KIND.PAUSE),
};

// The Web keyboard bindings live in controls.js, together with pointer activation and focus.
// Python's keyboard.py retains the historical terminal/desktop bindings.
