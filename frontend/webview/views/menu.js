// Title screen: mode cards, continue, and the two small panels (settings / help).
import { api } from "../api.js";
import { SettingsPanel } from "./settings_panel.js";
import { KEYWORDS, MECHANICS } from "../keywords.js";
import { bonusForLevel, levelInfo } from "../profile.js";

// Bump when the bundle changes: the title screen prints it, so "am I looking at the new
// build?" is answerable at a glance instead of being guessed (a stale browser bundle once
// looked exactly like "the redesign changed nothing").
const BUILD = "web-v9";

const MODES = [
  { id: "classic", name: "经典", desc: "5 层地图，打完 Boss 即通关", accent: "gold" },
  { id: "daily", name: "日挑战", desc: "每天一局，种子由后端决定", accent: "cyan" },
  { id: "endless", name: "无尽", desc: "没有终点，只有更深的层数", accent: "violet" },
];

export const MenuView = {
  props: ["store"],
  components: { SettingsPanel },
  data() {
    return {
      modes: MODES,
      available: null,
      error: "",
      build: BUILD,
      panel: "",
    };
  },
  computed: {
    busy() {
      return this.store.state.busy;
    },
    pointer() {
      return this.store.state.pointer;
    },
    continueInfo() {
      return this.store.state.continueInfo;
    },
    keywords() {
      return KEYWORDS;
    },
    mechanics() {
      return MECHANICS;
    },
    profile() {
      return this.store.state.profile;
    },
    levelInfo() {
      return levelInfo(this.profile.xp);
    },
    levelPercent() {
      const info = this.levelInfo;
      return Math.min(100, (info.xp / info.need) * 100);
    },
    bonus() {
      return bonusForLevel(this.levelInfo.level);
    },
    nextBonus() {
      return bonusForLevel(this.levelInfo.level + 1);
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
    resume() {
      if (this.busy) return;
      this.store.resume();
    },
    enabled(mode) {
      return !this.available || this.available.includes(mode.id);
    },
    togglePanel(name) {
      this.panel = this.panel === name ? "" : name;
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

      <div class="profile-card">
        <div class="profile-head">
          <span class="profile-level">Lv.{{ levelInfo.level }}</span>
          <span class="profile-xp num">{{ levelInfo.xp }} / {{ levelInfo.need }}</span>
        </div>
        <div class="profile-bar"><i :style="{ width: levelPercent + '%' }"></i></div>
        <p class="profile-bonus">本局加成：生命 +{{ bonus.hp }} · 金币 +{{ bonus.gold }}</p>
        <p class="profile-meta">{{ profile.runs }} 局 · {{ profile.wins }} 胜 · 最深层 {{ profile.bestFloor }}</p>
      </div>

      <button class="continue-card" type="button" v-if="pointer" :disabled="busy" @click="resume">
        <span class="continue-title">继续上一局</span>
        <span class="continue-info">{{ continueInfo }}</span>
      </button>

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

      <div class="menu-links">
        <button class="ghost-btn" type="button" @click="togglePanel('settings')">设置</button>
        <button class="ghost-btn" type="button" @click="togglePanel('help')">帮助</button>
      </div>

      <div class="menu-panel" v-if="panel === 'settings'">
        <settings-panel :store="store" />
      </div>

      <div class="menu-panel" v-else-if="panel === 'help'">
        <h3 class="overlay-sub">状态</h3>
        <ul class="keyword-list">
          <li v-for="item in keywords" :key="item.key"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
        </ul>
        <h3 class="overlay-sub">机制</h3>
        <ul class="keyword-list">
          <li v-for="item in mechanics" :key="item.name"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
        </ul>
      </div>

      <p class="menu-error" v-if="error || store.state.error">{{ error || store.state.error }}</p>
      <p class="menu-hint">点击模式开始 · 键盘 1-9 出牌 · E 结束回合 · Q 暂停</p>
      <p class="menu-build">{{ build }}</p>
    </div>
  </div>
  `,
};
