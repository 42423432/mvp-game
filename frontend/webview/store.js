// ViewModel: the single owner of state for the whole app (MVVM).
// It holds the backend DTO plus purely presentational state (targeting, floats, banner).
// No game rules live here: every mutation goes back through a contract command, and views
// reach it only through an intent (see input.js).

import { api, commands } from "./api.js";
import { formatEvent } from "./eventtext.js";
import { KIND } from "./input.js";

const { reactive, computed } = Vue;

const KIND_ALIASES = {
  attack: "attack", skill: "skill", power: "power",
  "攻击": "attack", "技能": "skill", "能力": "power",
};
const KIND_LABELS = { attack: "攻击", skill: "技能", power: "能力" };
const KIND_ICON = { attack: "sword", skill: "shield", power: "star" };

// The DTO sends the machine kind on hand cards but the localised label on choice cards.
// Normalising here keeps every renderer from guessing (and stops the old bug where all
// cards fell back to the attack body).
export function normalizeKind(value) {
  return KIND_ALIASES[String(value || "").trim().toLowerCase()] || "attack";
}

// The art pipeline only ships common/uncommon/rare frames; starters reuse common.
const FRAME_RARITIES = { uncommon: "uncommon", rare: "rare" };
// card_glow_* exists for the two higher rarities plus a power-card halo.
const GLOW_RARITIES = { uncommon: "uncommon", rare: "rare" };

function normalizeCard(card) {
  if (!card) return null;
  const kind = normalizeKind(card.type);
  return {
    ...card,
    kind,
    kindLabel: KIND_LABELS[kind],
    kindIcon: KIND_ICON[kind],
    frameRarity: FRAME_RARITIES[card.rarity] || "common",
    glow: GLOW_RARITIES[card.rarity] || (kind === "power" ? "power" : ""),
  };
}

export function createStore() {
  let floatSeq = 0;
  let bannerTimer = 0;

  const state = reactive({
    sessionId: null,
    view: null,
    menu: true,
    target: null,
    busy: false,
    error: "",
    banner: "",
    floats: [],
    log: [],
    mode: "classic",
    seed: null,
    turn: 0,
  });

  const session = computed(() => (state.view && state.view.session) || {});
  const combat = computed(() => (state.view && state.view.combat) || null);
  const screen = computed(() => (state.menu ? "menu" : (state.view && state.view.screen) || "boot"));
  const enemies = computed(() => (combat.value ? combat.value.enemies : []));
  const aliveEnemies = computed(() => enemies.value.filter((enemy) => enemy.alive));
  const hand = computed(() => (combat.value ? combat.value.hand.map(normalizeCard) : []));
  const choices = computed(() =>
    ((state.view && state.view.choices) || []).map((choice) => ({
      ...choice,
      card: normalizeCard(choice.card),
    })),
  );
  const story = computed(() => (state.view && state.view.story) || null);
  const deck = computed(() => (session.value.deck || []).map(normalizeCard));

  function assetUrl(name) {
    return `/assets/generated/${name}.png`;
  }

  function showFloats(events) {
    for (const event of events) {
      if (event.kind !== "damage") continue;
      const id = ++floatSeq;
      state.floats.push({
        id,
        target: event.target === "player" ? "player" : event.target,
        text: String(event.amount ?? 0),
        tone: (event.amount || 0) >= 15 ? "crit" : event.blocked ? "block" : "",
      });
      window.setTimeout(() => {
        const index = state.floats.findIndex((item) => item.id === id);
        if (index >= 0) state.floats.splice(index, 1);
      }, 900);
    }
    if (state.floats.length > 16) state.floats.splice(0, state.floats.length - 16);
  }

  function banner(text) {
    state.banner = text;
    window.clearTimeout(bannerTimer);
    bannerTimer = window.setTimeout(() => (state.banner = ""), 1100);
  }

  function sync(payload) {
    state.view = payload.state || payload;
    const turn = combat.value ? combat.value.turn : 0;
    if (turn && turn !== state.turn) {
      state.turn = turn;
      if (screen.value === "combat") banner(`第 ${turn} 回合`);
    } else if (!turn) {
      state.turn = 0;
    }
    if (!state.target || !aliveEnemies.value.some((enemy) => enemy.id === state.target)) {
      state.target = aliveEnemies.value.length ? aliveEnemies.value[0].id : null;
    }
  }

  async function start(mode = state.mode) {
    state.error = "";
    state.log = [];
    state.floats = [];
    state.turn = 0;
    state.busy = true;
    try {
      // daily owns its own seed on the backend, so we must not send one.
      const seed = mode === "daily" ? null : Math.floor(Math.random() * 1_000_000);
      const created = await api.create(mode, seed);
      state.sessionId = created.session_id;
      state.mode = mode;
      state.seed = (created.state.session || {}).seed ?? seed;
      state.menu = false;
      sync(created);
    } catch (err) {
      state.error = err.message;
    } finally {
      state.busy = false;
    }
  }

  function toMenu() {
    state.menu = true;
    state.sessionId = null;
    state.view = null;
    state.log = [];
    state.floats = [];
    state.error = "";
  }

  async function send(command) {
    if (!state.sessionId || state.busy) return;
    state.busy = true;
    state.error = "";
    try {
      const payload = await api.command(state.sessionId, command);
      for (const line of (payload.events || []).flatMap(formatEvent)) state.log.push(line);
      if (state.log.length > 220) state.log.splice(0, state.log.length - 220);
      showFloats(payload.events || []);
      sync(payload);
    } catch (err) {
      state.error = err.message;
    } finally {
      state.busy = false;
    }
  }

  function cycleTarget(direction = 1) {
    const alive = aliveEnemies.value;
    if (!alive.length) return;
    const current = alive.findIndex((enemy) => enemy.id === state.target);
    const next = (current + direction + alive.length) % alive.length;
    state.target = alive[next].id;
  }

  function moveFocus(direction) {
    const active = document.activeElement;
    if (!active || typeof active.blur !== "function") return;
    const focusables = Array.from(
      document.querySelectorAll(".option:not([disabled]), .card:not(.unplayable), .enemy:not(.dead), .mode-card")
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
    if (!intent) return;
    switch (intent.kind) {
      case KIND.PLAY_CARD: {
        const card = hand.value.find((item) => item.uid === intent.payload.ref);
        if (!card) return;
        if (!card.playable) {
          state.error = "能量不足";
          return;
        }
        if (card.targeted && !state.target) {
          state.error = "需要先选择一个目标";
          return;
        }
        send(commands.playCard(card.uid, card.targeted ? state.target : null));
        return;
      }
      case KIND.SELECT_TARGET: {
        const enemy = aliveEnemies.value.find((item) => item.id === intent.payload.target);
        if (enemy) state.target = enemy.id;
        return;
      }
      case KIND.END_TURN:
        if (screen.value === "combat") send(commands.endTurn());
        return;
      case KIND.USE_POTION: {
        const potion = (session.value.potions || []).find((item) => item.index === intent.payload.index);
        if (!potion || potion.usable === false) return;
        send(commands.usePotion(potion.index, state.target, potion.id));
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
        const active = document.activeElement;
        if (active && typeof active.click === "function") active.click();
        return;
      }
      case KIND.CANCEL:
        state.error = "";
        state.target = aliveEnemies.value.length ? aliveEnemies.value[0].id : null;
        return;
      case KIND.NAVIGATE:
        if (intent.payload.direction === "target") cycleTarget(1);
        else moveFocus(intent.payload.direction);
        return;
      case KIND.PAUSE:
        toMenu();
        return;
      default:
        state.error = `未知意图：${intent.kind}`;
    }
  }

  return {
    state, session, combat, screen, enemies, aliveEnemies, hand, choices, story, deck,
    start, toMenu, handleIntent, assetUrl,
  };
}
