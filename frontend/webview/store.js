// ViewModel: the single owner of state for the whole app (MVVM).
// It holds the backend DTO plus purely presentational state (targeting, floats, banner, pause,
// deck drawer, settings). No game rules live here: every mutation goes back through a contract
// command, and views reach it only through an intent (see input.js).

import { api, commands } from "./api.js";
import { formatEvent } from "./eventtext.js";
import { KIND } from "./input.js";
import * as audio from "./audio.js";
import { applySettings, loadSettings, saveSettings } from "./settings.js";
import { describeRun, forgetRun, loadRunPointer, rememberRun } from "./session.js";
import { awardRun, levelInfo, loadProfile, saveProfile } from "./profile.js";

const { reactive, computed } = Vue;

const KIND_ALIASES = {
  attack: "attack", skill: "skill", power: "power",
  "攻击": "attack", "技能": "skill", "能力": "power",
};
const KIND_LABELS = { attack: "攻击", skill: "技能", power: "能力" };
const KIND_ICON = { attack: "sword", skill: "shield", power: "star" };

// Backend event -> synthesised cue. Anything unmapped is silent on purpose.
const CUE_BY_KIND = {
  card_played: "play_card",
  block_gain: "block",
  energy: "energy",
  heal: "heal",
  potion_used: "energy",
  enemy_died: "hit",
  combat_won: "victory",
  defeat: "defeat",
};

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

function cueFor(event) {
  if (!event) return null;
  if (event.kind === "damage") return "hit";
  if (event.kind === "gold") return Number(event.amount) > 0 ? "coin" : null;
  return CUE_BY_KIND[event.kind] || null;
}

export function createStore() {
  let floatSeq = 0;
  let bannerTimer = 0;
  let shakeTimer = 0;
  let quoteTimer = 0;
  let shuffleTimer = 0;
  let showcaseTimer = 0;

  const pointer = loadRunPointer();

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
    shake: false,
    shuffling: false,
    showcase: null,
    showcaseMs: 1800,
    pauseOpen: false,
    deckOpen: false,
    deckTab: "deck",
    settings: loadSettings(),
    profile: loadProfile(),
    lastAward: null,
    pointer,
    continueInfo: describeRun(pointer),
    otherTab: false,
    gestureConnected: false,
    gestureLast: "",
    gestureSelected: null,
    gestureSelectedName: "",
    gestureSelectedIndex: null,
    gesturePotionMode: false,
    gesturePotionIndex: null,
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
  const pileCards = computed(() => {
    const piles = (combat.value && combat.value.pile_cards) || {};
    return {
      draw: (piles.draw || []).map(normalizeCard),
      discard: (piles.discard || []).map(normalizeCard),
      exhaust: (piles.exhaust || []).map(normalizeCard),
    };
  });

  applySettings(state.settings);
  audio.configure(state.settings);

  function assetUrl(name) {
    return `/assets/generated/${name}.png`;
  }

  function refreshPointer() {
    state.pointer = loadRunPointer();
    state.continueInfo = describeRun(state.pointer);
  }

  function remember() {
    if (state.menu || !state.sessionId) return;
    if (screen.value === "victory" || screen.value === "defeat") {
      // A finished run has nothing to continue: drop the pointer instead of resuming the ledger.
      forgetRun();
      refreshPointer();
      return;
    }
    rememberRun({
      sessionId: state.sessionId,
      mode: state.mode,
      floor: (session.value && session.value.floor) || 1,
      savedAt: Date.now(),
    });
    refreshPointer();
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

  function playCues(events) {
    let played = 0;
    for (const event of events) {
      const cue = cueFor(event);
      if (!cue) continue;
      played += 1;
      if (played > 6) break;
      audio.play(cue);
    }
  }

  // The elbow card is a gag: it shakes the table and drops the meme "man" on top of the hit.
  function triggerShake(milliseconds = 520) {
    state.shake = true;
    window.clearTimeout(shakeTimer);
    shakeTimer = window.setTimeout(() => (state.shake = false), milliseconds);
  }

  // Cards with a hand-made face get a beat: the art flies up over the field, then blurs away
  // with the voice line. Duration follows the sample (and the elbow's delayed second line).
  const SHOWCASE_SAMPLE = { elbow: "elbow", chicken_beauty: "chicken", fish_guts: "guts" };

  function showCardShowcase(card) {
    const sample = SHOWCASE_SAMPLE[card.card_id];
    if (!sample) return;
    const spoken = sample === "elbow"
      ? 1150 + (audio.sampleDuration("quote") || 1.44) * 1000
      : (audio.sampleDuration(sample) || 1.8) * 1000;
    state.showcase = { art: card.art, card: card.card_id };
    state.showcaseMs = Math.round(spoken + 220);
    window.clearTimeout(showcaseTimer);
    showcaseTimer = window.setTimeout(() => (state.showcase = null), state.showcaseMs);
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
    remember();
    awardProfileIfFinished();
  }

  // Meta XP is granted once per session id, when the ledger screen first appears.
  function awardProfileIfFinished() {
    const view = state.view;
    if (!view || !state.sessionId) return;
    const screenName = view.screen;
    if (screenName !== "victory" && screenName !== "defeat") return;
    const sessionBlock = view.session || {};
    const result = awardRun(state.profile, {
      sessionId: state.sessionId,
      floor: sessionBlock.floor || 0,
      victory: screenName === "victory",
    });
    if (!result.gained) return;
    state.profile = result.profile;
    saveProfile(state.profile);
    state.lastAward = { gained: result.gained, level: result.info.level, leveled: result.leveled };
  }

  async function start(mode = state.mode) {
    state.error = "";
    state.log = [];
    state.floats = [];
    state.turn = 0;
    state.lastAward = null;
    state.pauseOpen = false;
    state.deckOpen = false;
    state.busy = true;
    try {
      // daily owns its own seed on the backend, so we must not send one.
      const seed = mode === "daily" ? null : Math.floor(Math.random() * 1_000_000);
      const created = await api.create(mode, seed, levelInfo(state.profile.xp).level);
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

  // Resume is one GET: the server persisted every command, we only kept the session id.
  async function resume() {
    const saved = loadRunPointer();
    if (!saved) {
      state.error = "没有可继续的对局";
      return;
    }
    state.busy = true;
    state.error = "";
    state.log = [];
    state.floats = [];
    state.turn = 0;
    state.pauseOpen = false;
    state.deckOpen = false;
    try {
      const payload = await api.state(saved.sessionId);
      const sessionBlock = (payload.state || {}).session || {};
      state.sessionId = saved.sessionId;
      state.mode = sessionBlock.mode || saved.mode || "classic";
      state.menu = false;
      sync(payload);
    } catch (err) {
      // A restarted server with the memory store (or a cleared var/) is the usual cause.
      forgetRun();
      refreshPointer();
      state.error = "上一局已经不存在了，请重新开始";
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
    state.pauseOpen = false;
    state.deckOpen = false;
  }

  // Abandoning is the only action that forgets the pointer: everything else keeps it.
  function abandon() {
    forgetRun();
    refreshPointer();
    toMenu();
  }

  function openPause() {
    // Nothing to pause on the title screen or on the result screen.
    if (state.menu || screen.value === "victory" || screen.value === "defeat") return;
    state.pauseOpen = true;
  }

  function closePause() {
    state.pauseOpen = false;
  }

  function openDeck(tab = "deck") {
    state.deckTab = tab;
    state.deckOpen = true;
  }

  function closeDeck() {
    state.deckOpen = false;
  }

  function updateSettings(patch) {
    Object.assign(state.settings, patch);
    saveSettings(state.settings);
    applySettings(state.settings);
    audio.configure(state.settings);
  }

  function markOtherTab() {
    state.otherTab = true;
    refreshPointer();
  }

  function clearOtherTab() {
    state.otherTab = false;
  }

  async function send(command) {
    if (!state.sessionId || state.busy) return;
    state.busy = true;
    state.error = "";
    try {
      const payload = await api.command(state.sessionId, command);
      const events = payload.events || [];
      for (const line of events.flatMap(formatEvent)) state.log.push(line);
      if (state.log.length > 220) state.log.splice(0, state.log.length - 220);
      showFloats(events);
      playCues(events);
      // The played card is still in the pre-command hand here, which is how we know its face.
      for (const event of events) {
        if (event.kind !== "card_played") continue;
        const played = hand.value.find((card) => card.card_id === event.card && card.art);
        if (played) showCardShowcase(played);
      }
      if (events.some((event) => event.kind === "card_played" && event.card === "elbow")) {
        // "man ... what can I say": the second line lands after the first, and a fast repeat
        // replaces the pending quote instead of stacking phrases on top of each other.
        audio.playSample("elbow");
        triggerShake();
        window.clearTimeout(quoteTimer);
        quoteTimer = window.setTimeout(() => audio.playSample("quote"), 1150);
      }
      if (events.some((event) => event.kind === "card_played" && event.card === "chicken_beauty")) {
        audio.playSample("chicken");
      }
      if (events.some((event) => event.kind === "card_played" && event.card === "fish_guts")) {
        audio.playSample("guts");
      }
      sync(payload);
      // The waste pile only cycles when the draw pile runs dry: say so, visibly and audibly.
      if (events.some((event) => event.kind === "reshuffle")) {
        state.shuffling = true;
        window.clearTimeout(shuffleTimer);
        shuffleTimer = window.setTimeout(() => (state.shuffling = false), 700);
        audio.play("shuffle");
        banner("废牌堆重新洗牌");
      }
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
    if (/^(input|textarea|select)$/i.test(active.tagName || "")) return;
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
    // While paused the game is frozen: only the pause toggle and Cancel get through.
    if (state.pauseOpen) {
      if (intent.kind === KIND.PAUSE || intent.kind === KIND.CANCEL) state.pauseOpen = false;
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

  return {
    state, session, combat, screen, enemies, aliveEnemies, hand, choices, story, deck, pileCards,
    start, resume, abandon, toMenu, handleIntent, assetUrl,
    openPause, closePause, openDeck, closeDeck, updateSettings, markOtherTab, clearOtherTab,
  };
}
