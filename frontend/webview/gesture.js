// Gesture input bridge: the camera process publishes labels over SSE; this module turns them
// into the same intents the keyboard uses, so the browser game needs no second session.

import { input } from "./input.js";

const FINGERS = {
  fingers_1: 1,
  fingers_2: 2,
  fingers_3: 3,
  fingers_4: 4,
  fingers_5: 5,
};

export function startGestureBridge(store) {
  if (typeof window === "undefined" || typeof window.EventSource !== "function") return null;

  let selected = null;
  let potionMode = false;
  let potionIndex = null;
  let lastAcceptedAt = 0;
  let lastAcceptedGesture = "";
  const MIN_CONFIDENCE = 0.65;
  const ACTION_COOLDOWN_MS = 180;
  const REPEAT_COOLDOWN_MS = 450;

  const combat = () => store.screen.value === "combat";
  const hand = () => store.hand.value;
  const alive = () => store.aliveEnemies.value;
  const potions = () => (store.session.value && store.session.value.potions) || [];
  const target = () => store.state.target || (alive()[0] && alive()[0].id) || null;
  const set = (patch) => Object.assign(store.state, patch);

  function clearSelection() {
    selected = null;
    potionMode = false;
    potionIndex = null;
    set({
      gestureSelected: null,
      gestureSelectedName: "",
      gestureSelectedIndex: null,
      gesturePotionMode: false,
      gesturePotionIndex: null,
    });
  }

  function selectCard(number) {
    const card = hand()[number - 1];
    if (!card) return;
    selected = card.uid;
    set({
      gestureSelected: card.uid,
      gestureSelectedName: card.name || "",
      gestureSelectedIndex: number,
      gesturePotionMode: false,
      gesturePotionIndex: null,
    });
  }

  function cycleTarget(step) {
    const ids = alive().map((enemy) => enemy.id);
    if (!ids.length) return;
    const current = ids.indexOf(store.state.target);
    const next = ids[(current + step + ids.length) % ids.length];
    store.handleIntent(input.selectTarget(next));
  }

  function cyclePotion(step) {
    const list = potions();
    if (!list.length) return;
    let position = list.findIndex((potion) => potion.index === potionIndex);
    if (position < 0) position = 0;
    position = (position + step + list.length) % list.length;
    potionIndex = list[position].index;
    set({ gesturePotionIndex: potionIndex });
  }

  function togglePotion() {
    if (!combat() || !potions().length) return;
    potionMode = !potionMode;
    potionIndex = null;
    selected = null;
    set({
      gesturePotionMode: potionMode,
      gesturePotionIndex: null,
      gestureSelected: null,
      gestureSelectedName: "",
      gestureSelectedIndex: null,
    });
  }

  function confirm() {
    if (!combat()) {
      store.handleIntent(input.confirm());
      return;
    }
    if (potionMode) {
      const potion = potions().find((item) => item.index === potionIndex);
      if (!potion) return;
      store.handleIntent(input.usePotion(potion.index, target()));
      clearSelection();
      return;
    }
    if (selected === null) return;
    const card = hand().find((item) => item.uid === selected);
    if (!card) {
      clearSelection();
      return;
    }
    store.handleIntent(input.playCard(card.uid, target()));
    clearSelection();
  }

  function cancel() {
    store.handleIntent(input.cancel());
    clearSelection();
  }

  function endTurn() {
    if (combat()) {
      store.handleIntent(input.endTurn());
      clearSelection();
      return;
    }
    // Outside combat "wave" means leave/continue: pick the last enabled option.
    const options = store.choices.value || [];
    const last = [...options].reverse().find((choice) => choice.enabled !== false);
    if (last) store.handleIntent(input.chooseOption(last.index));
  }

  function handle(data) {
    const gesture = data && data.gesture;
    if (!gesture) return;
    const confidence = Number(data.confidence ?? 1);
    if (confidence < MIN_CONFIDENCE) return;
    const now = performance.now();
    if (now - lastAcceptedAt < ACTION_COOLDOWN_MS) return;
    if (gesture === lastAcceptedGesture && now - lastAcceptedAt < REPEAT_COOLDOWN_MS) return;
    lastAcceptedAt = now;
    lastAcceptedGesture = gesture;
    set({ gestureLast: gesture });

    if (gesture in FINGERS) {
      const number = FINGERS[gesture];
      if (!combat()) {
        const choice = (store.choices.value || [])[number - 1];
        if (choice && choice.enabled !== false) store.handleIntent(input.chooseOption(choice.index));
        return;
      }
      if (potionMode) {
        const potion = potions()[number - 1];
        if (potion) {
          potionIndex = potion.index;
          set({ gesturePotionIndex: potion.index });
        }
        return;
      }
      selectCard(number);
      return;
    }

    if (gesture === "swipe_left" || gesture === "swipe_right") {
      if (!combat()) return;
      const step = gesture === "swipe_left" ? -1 : 1;
      if (potionMode) cyclePotion(step);
      else cycleTarget(step);
      return;
    }

    if (gesture === "thumb_up" || gesture === "pinch") {
      confirm();
      return;
    }
    if (gesture === "thumb_down") {
      cancel();
      return;
    }
    if (gesture === "wave_off" || gesture === "palm_push") {
      endTurn();
      return;
    }
    if (gesture === "open_palm") {
      togglePotion();
      return;
    }
    if (gesture === "fist") {
      store.handleIntent(input.pause());
    }
  }

  const source = new EventSource("/gesture/stream");
  source.onopen = () => set({ gestureConnected: true });
  source.onerror = () => set({ gestureConnected: false });
  source.onmessage = (event) => {
    try {
      handle(JSON.parse(event.data));
    } catch (_) {
      // Ignore malformed frames; the next gesture should still work.
    }
  };

  return { handle, close: () => source.close() };
}
