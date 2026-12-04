// Selection, confirmation and window affordances share one intent boundary.
import {commands} from "../api.js";
import {KIND, input} from "../input.js";

export function createInteraction({state, views, send, isActive, document}) {
  const {session, screen, hand, choices, aliveEnemies} = views;
  function openPause() {
    if (!isActive()) return false;
    // Nothing to pause on the title screen or on the result screen.
    if (state.menu || screen.value === "victory" || screen.value === "defeat") return;
    cancelSelection();
    state.confirmEndTurn = false;
    state.pauseOpen = true;
  }

  function closePause() {
    if (!isActive()) return false;
    state.pauseOpen = false;
  }

  function openDeck(tab = "deck") {
    if (!isActive()) return false;
    if (state.menu || !state.sessionId) return;
    cancelSelection();
    state.confirmEndTurn = false;
    state.deckTab = tab;
    state.deckOpen = true;
  }

  function closeDeck() {
    if (!isActive()) return false;
    state.deckOpen = false;
  }

  function openHelp() {
    if (!isActive()) return false;
    cancelSelection();
    state.confirmEndTurn = false;
    state.helpOpen = true;
  }

  function closeHelp() {
    if (!isActive()) return false;
    state.helpOpen = false;
  }

  function cancelSelection() {
    if (!isActive()) return false;
    state.selection = null;
    state.gestureSelected = null;
    state.gestureSelectedName = "";
    state.gestureSelectedIndex = null;
    state.gesturePotionMode = false;
    state.gesturePotionIndex = null;
  }

  function interactionBlocked() {
    return !isActive() || state.needsRecovery || state.busy || state.pauseOpen || state.helpOpen || state.deckOpen || state.confirmEndTurn;
  }

  function selectCard(uid) {
    if (!isActive()) return false;
    if (interactionBlocked() || screen.value !== "combat") return false;
    const card = hand.value.find((item) => item.uid === uid);
    if (!card || !card.playable) {
      state.error = card ? "这张牌现在打不出" : "这张牌已不在手牌中";
      return false;
    }
    state.error = "";
    state.selection = { kind: "card", id: card.uid, label: card.name, targeted: card.targeted };
    state.gestureSelected = card.uid;
    state.gestureSelectedName = card.name;
    state.gestureSelectedIndex = hand.value.indexOf(card) + 1;
    return true;
  }

  function selectPotion(index) {
    if (!isActive()) return false;
    if (interactionBlocked() || screen.value !== "combat") return false;
    const potion = (session.value.potions || []).find((item) => item.index === index);
    if (!potion || potion.usable === false) return false;
    cancelSelection();
    state.selection = { kind: "potion", index, potionId: potion.id, label: potion.name };
    state.gesturePotionIndex = index;
    return true;
  }

  function selectChoice(index) {
    if (!isActive()) return false;
    if (interactionBlocked() || screen.value === "combat") return false;
    const choice = choices.value.find((item) => item.index === index);
    if (!choice || choice.enabled === false) return false;
    cancelSelection();
    state.selection = { kind: "choice", index, label: choice.label };
    return true;
  }

  function commitSelection(targetId = null) {
    if (!isActive()) return false;
    if (interactionBlocked() || !state.selection) return false;
    const selected = state.selection;
    const target = targetId ?? state.target;
    if (targetId !== null && !aliveEnemies.value.some((enemy) => enemy.id === targetId)) return false;
    // Clear before dispatch so a held key or a second pointer-up cannot submit twice.
    cancelSelection();
    if (selected.kind === "card") {
      handleIntent(input.playCard(selected.id, target));
    } else if (selected.kind === "potion") {
      const current = (session.value.potions || []).find((item) => item.index === selected.index);
      if (!current || current.id !== selected.potionId) return false;
      handleIntent(input.usePotion(selected.index, target, selected.potionId));
    } else if (selected.kind === "choice") {
      handleIntent(input.chooseOption(selected.index));
    }
    return true;
  }

  function requestEndTurn() {
    if (!isActive()) return false;
    if (interactionBlocked() || screen.value !== "combat") return false;
    cancelSelection();
    state.confirmEndTurn = true;
    return true;
  }

  function confirmEndTurn() {
    if (!isActive()) return false;
    if (!state.confirmEndTurn || state.busy || state.pauseOpen || state.helpOpen) return false;
    state.confirmEndTurn = false;
    cancelSelection();
    send(commands.endTurn());
    return true;
  }

  function cycleTarget(direction = 1) {
    if (!isActive()) return false;
    const alive = aliveEnemies.value;
    if (!alive.length) return;
    const current = alive.findIndex((enemy) => enemy.id === state.target);
    const next = (current + direction + alive.length) % alive.length;
    state.target = alive[next].id;
  }

  function moveFocus(direction) {
    if (!isActive()) return false;
    const active = document?.activeElement;
    if (!active || typeof active.blur !== "function") return;
    if (/^(input|textarea|select)$/i.test(active.tagName || "")) return;
    const focusables = Array.from(
      document.querySelectorAll("[data-choice-index]:not([disabled]), [data-card-uid]:not(.unplayable), [data-enemy-id]:not(.dead), .mode-card")
    );
    const index = focusables.indexOf(active);
    if (index < 0) {
      if (focusables.length) focusables[0].focus();
      return;
    }
    const step = direction === "up" ? -1 : 1;
    const next = focusables[(index + step + focusables.length) % focusables.length];
    if (next) next.focus();
  }

  function handleIntent(intent) {
    if (!isActive() || !intent) return;
    // While paused the game is frozen: only the pause toggle and Cancel get through.
    if (state.pauseOpen) {
      if (intent.kind === KIND.PAUSE || intent.kind === KIND.CANCEL) state.pauseOpen = false;
      return;
    }
    if (state.helpOpen || state.deckOpen) {
      if (intent.kind === KIND.CANCEL) {
        state.helpOpen = false;
        state.deckOpen = false;
      }
      return;
    }
    if (state.confirmEndTurn) {
      if (intent.kind === KIND.CONFIRM) confirmEndTurn();
      else if (intent.kind === KIND.CANCEL) state.confirmEndTurn = false;
      return;
    }
    switch (intent.kind) {
      case KIND.PLAY_CARD: {
        const card = hand.value.find((item) => item.uid === intent.payload.ref);
        if (!card) return;
        if (!card.playable) {
          state.error = "能量不足";
          return;
        }
        const target = intent.payload.target ?? state.target;
        if (card.targeted && !aliveEnemies.value.some((enemy) => enemy.id === target)) {
          state.error = "需要先选择一个目标";
          return;
        }
        cancelSelection();
        send(commands.playCard(card.uid, card.targeted ? target : null));
        return;
      }
      case KIND.SELECT_TARGET: {
        const enemy = aliveEnemies.value.find((item) => item.id === intent.payload.target);
        if (enemy) state.target = enemy.id;
        return;
      }
      case KIND.END_TURN:
        requestEndTurn();
        return;
      case KIND.USE_POTION: {
        const potion = (session.value.potions || []).find((item) => item.index === intent.payload.index);
        if (!potion || potion.usable === false) return;
        const potionTarget = intent.payload.target ?? state.target;
        if (intent.payload.potion_id && potion.id !== intent.payload.potion_id) return;
        if (potionTarget && !aliveEnemies.value.some((enemy) => enemy.id === potionTarget)) return;
        cancelSelection();
        send(commands.usePotion(potion.index, potionTarget, potion.id));
        return;
      }
      case KIND.CHOOSE_OPTION: {
        const choice = choices.value.find((item) => item.index === intent.payload.index);
        if (!choice || choice.enabled === false) return;
        send(commands.chooseOption(choice.index));
        return;
      }
      // No backend command exists for these: they are window-level affordances.
      case KIND.CONFIRM: {
        if (state.selection) {
          commitSelection();
          return;
        }
        const active = document?.activeElement;
        if (active && typeof active.click === "function") active.click();
        return;
      }
      case KIND.CANCEL:
        cancelSelection();
        state.error = "";
        state.deckOpen = false;
        state.target = aliveEnemies.value.length ? aliveEnemies.value[0].id : null;
        return;
      case KIND.NAVIGATE:
        if (intent.payload.direction === "target") cycleTarget(1);
        else moveFocus(intent.payload.direction);
        return;
      case KIND.PAUSE:
        openPause();
        return;
      default:
        state.error = `未知意图：${intent.kind}`;
    }
  }

  return { openPause, closePause, openDeck, closeDeck, openHelp, closeHelp,
    cancelSelection, selectCard, selectPotion, selectChoice, commitSelection,
    requestEndTurn, confirmEndTurn, handleIntent, cycleTarget };
}
