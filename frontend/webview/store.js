// ViewModel: the single owner of state for the whole app (MVVM).
// It holds the backend DTO plus purely presentational state (targeting, floats, banner).
// No game rules live here: every mutation goes back through a contract command.

import { api, commands } from "./api.js";

const { reactive, computed } = Vue;

const KIND_KEY = { "攻击": "attack", "技能": "skill", "能力": "power" };

export function createStore() {
  const state = reactive({
    sessionId: null,
    view: null,
    target: null,
    busy: false,
    error: "",
    banner: "",
    floats: [],
    log: [],
    mode: "classic",
  });

  const session = computed(() => (state.view && state.view.session) || {});
  const combat = computed(() => (state.view && state.view.combat) || null);
  const screen = computed(() => (state.view && state.view.screen) || "boot");
  const enemies = computed(() => (combat.value ? combat.value.enemies : []));
  const aliveEnemies = computed(() => enemies.value.filter((enemy) => enemy.alive));
  const hand = computed(() => (combat.value ? combat.value.hand : []));
  const choices = computed(() => (state.view && state.view.choices) || []);
  const story = computed(() => (state.view && state.view.story) || null);

  function assetUrl(folder, name) {
    return `/assets/generated/${name}.png`;
  }

  function cardBody(kind) {
    return assetUrl("generated", `card_body_${KIND_KEY[kind] || "attack"}`);
  }

  function cardFrame(rarity) {
    return assetUrl("generated", `card_frame_${rarity || "common"}`);
  }

  const kindIcon = { "攻击": "sword", "技能": "shield", "能力": "star" };

  function intentIcon(intent) {
    const kind = (intent && intent.kind) || "attack";
    const map = { attack: "attack", attack_multi: "attack_multi", block: "block", debuff: "debuff", buff: "buff" };
    return assetUrl("generated", `icon_${map[kind] || "attack"}`);
  }

  function isHostile(intent) {
    const kind = (intent && intent.kind) || "";
    return kind === "attack" || kind === "attack_multi" || kind === "composite";
  }

  function pushLog(lines) {
    for (const line of lines) {
      state.log.push(line);
    }
    if (state.log.length > 220) {
      state.log.splice(0, state.log.length - 220);
    }
  }

  function describeEvent(event) {
    switch (event.kind) {
      case "damage":
        return { text: `伤害 ${event.amount}${event.blocked ? `（格挡 ${event.blocked}）` : ""}`, tone: event.target === "player" ? "bad" : "good" };
      case "block_gain":
        return { text: `格挡 +${event.amount}`, tone: "good" };
      case "status":
        return { text: `状态 ${event.status} ${event.amount}`, tone: "enemy" };
      case "enemy_died":
        return { text: `${event.name} 倒下`, tone: "good" };
      case "combat_won":
        return { text: "战斗胜利", tone: "good" };
      case "defeat":
        return { text: "你倒下了…", tone: "bad" };
      case "heal":
        return { text: `${event.name ? event.name + " " : ""}回复 ${event.amount}`, tone: "good" };
      case "card_played":
        return { text: `打出 ${event.name}`, tone: "" };
      case "enemy_turn":
        return { text: `— 第 ${event.turn} 回合 · 敌人行动 —`, tone: "head" };
      default:
        return null;
    }
  }

  function consumeEvents(events) {
    const lines = [];
    for (const event of events || []) {
      const line = describeEvent(event);
      if (line) lines.push(line);
    }
    pushLog(lines);
    showFloats(events || []);
  }

  function showFloats(events) {
    for (const event of events) {
      if (event.kind !== "damage") continue;
      const crit = (event.amount || 0) >= 15;
      state.floats.push({
        id: Math.random().toString(36).slice(2),
        target: event.target,
        text: String(event.amount),
        className: crit ? "crit" : event.blocked ? "block" : "",
      });
    }
    if (state.floats.length > 12) state.floats.splice(0, state.floats.length - 12);
  }

  function sync(payload) {
    state.view = payload.state || payload;
    if (!state.target || !aliveEnemies.value.some((enemy) => enemy.id === state.target)) {
      state.target = aliveEnemies.value.length ? aliveEnemies.value[0].id : null;
    }
  }

  async function boot(mode = state.mode, seed = 21) {
    state.error = "";
    state.log = [];
    try {
      const created = await api.create(mode, seed);
      state.sessionId = created.session_id;
      sync(created);
      state.banner = created.state.screen === "combat" ? "第 1 回合" : "";
      window.setTimeout(() => (state.banner = ""), 900);
    } catch (err) {
      state.error = err.message;
    }
  }

  async function send(command) {
    if (!state.sessionId || state.busy) return;
    state.busy = true;
    state.error = "";
    try {
      const payload = await api.command(state.sessionId, command);
      consumeEvents(payload.events);
      sync(payload);
    } catch (err) {
      state.error = err.message;
    } finally {
      state.busy = false;
    }
  }

  function playCard(card) {
    if (!card.playable) {
      state.error = "能量不足";
      return;
    }
    const target = card.targeted ? state.target : null;
    if (card.targeted && !target) {
      state.error = "需要先选择一个目标";
      return;
    }
    send(commands.playCard(card.uid, target));
  }

  function endTurn() {
    send(commands.endTurn());
    state.banner = "";
  }

  function usePotion(potion) {
    if (!potion || potion.usable === false) return;
    send(commands.usePotion(potion.index, state.target, potion.id));
  }

  function selectTarget(enemy) {
    if (!enemy.alive) return;
    state.target = enemy.id;
  }

  function chooseOption(index) {
    send(commands.chooseOption(index));
  }

  return {
    state, session, combat, screen, enemies, aliveEnemies, hand, choices, story,
    boot, playCard, endTurn, usePotion, selectTarget, chooseOption,
    cardBody, cardFrame, kindIcon, intentIcon, isHostile, assetUrl,
  };
}
