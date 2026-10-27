// Title screen: mode cards instead of a bare button, mirrors the pygame start menu.
import { api } from "../api.js";

// Bump when the bundle changes: the title screen prints it, so "am I looking at the new
// build?" is answerable at a glance instead of being guessed (a stale browser bundle once
// looked exactly like "the redesign changed nothing").
const BUILD = "web-v8";

const MODES = [
  { id: "classic", name: "经典", desc: "5 层地图，打完 Boss 即通关", accent: "gold" },
  { id: "daily", name: "日挑战", desc: "每天一局，种子由后端决定", accent: "cyan" },
  { id: "endless", name: "无尽", desc: "没有终点，只有更深的层数", accent: "violet" },
];

export const MenuView = {
  props: ["store"],
  data() {
    return { modes: MODES, available: null, error: "", build: BUILD };
  },
  computed: {
    busy() {
      return this.store.state.busy;
    },
  },
  async mounted() {
    try {
      const health = await api.health();
      this.available = health.modes || null;
    } catch (err) {
      this.error = err.message;
    }
  },
  methods: {
    pick(mode) {
      if (this.busy) return;
      this.store.start(mode.id);
    },
    enabled(mode) {
      return !this.available || this.available.includes(mode.id);
    },
  },
  template: `
  <div class="stage menu-stage">
    <div class="bg-vignette" aria-hidden="true"></div>
    <div class="bg-dust" aria-hidden="true"></div>

    <div class="menu-card">
      <h1 class="logo">Card Depths</h1>
      <p class="logo-sub">卡牌深渊 · 回合制卡牌 Roguelike</p>
      <img class="lockup" src="/assets/generated/title_lockup.png" alt="">

      <div class="modes">
        <button
          class="mode-card"
          type="button"
          v-for="mode in modes"
          :key="mode.id"
          :class="[mode.accent, { disabled: !enabled(mode) }]"
          :disabled="!enabled(mode) || busy"
          @click="pick(mode)"
        >
          <span class="mode-name">{{ mode.name }}</span>
          <span class="mode-desc">{{ mode.desc }}</span>
        </button>
      </div>

      <p class="menu-error" v-if="error || store.state.error">{{ error || store.state.error }}</p>
      <p class="menu-hint">点击模式开始 · 键盘 1-9 出牌 · E 结束回合 · Q 返回菜单</p>
      <p class="menu-build">{{ build }}</p>
    </div>
  </div>
  `,
};
