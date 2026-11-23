// 标题屏：竖排题名 + 朱印，三卷玩法，继续半卷，右侧设置/帮助。
import { api } from "../api.js";
import { SettingsPanel } from "./settings_panel.js";
import { StageBackdrop } from "./chrome.js";
import { KEYWORDS, MECHANICS } from "../keywords.js";

// Bump when the bundle changes: the title screen prints it, so "am I looking at the new
// build?" is answerable at a glance instead of being guessed (a stale browser bundle once
// looked exactly like "the redesign changed nothing").
const BUILD = "ink-v1";

const MODES = [
  { id: "classic", name: "经典", desc: "5 层地图，打完 Boss 即通关" },
  { id: "daily", name: "日挑战", desc: "每天一局，种子由后端决定" },
  { id: "endless", name: "无尽", desc: "没有终点，只有更深的层数" },
];

const TITLE_CHARS = ["卡", "牌", "深", "渊"];

export const MenuView = {
  props: ["store"],
  components: { SettingsPanel, StageBackdrop },
  data() {
    return {
      modes: MODES,
      available: null,
      error: "",
      build: BUILD,
      panel: "",
      titleChars: TITLE_CHARS,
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
    <stage-backdrop />

    <div class="menu-body">
      <div class="menu-left">
        <div class="brand">
          <h1 class="brand-title">
            <span class="brand-chars"><span v-for="char in titleChars" :key="char">{{ char }}</span></span>
            <span class="brand-seal">渊</span>
          </h1>
          <p class="brand-en">Card Depths</p>
          <p class="brand-sub">回合制卡牌 Roguelike</p>
        </div>
      </div>

      <div class="menu-center">
        <button class="continue-scroll" type="button" v-if="pointer" :disabled="busy" @click="resume">
          <span class="continue-title">继续上一局</span>
          <span class="continue-info">{{ continueInfo }}</span>
        </button>

        <div class="modes">
          <button
            class="mode-scroll"
            type="button"
            v-for="mode in modes"
            :key="mode.id"
            :class="{ disabled: !enabled(mode) }"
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

        <div class="menu-foot">
          <span>点击卷轴开始 · 键盘 1-9 出牌 · E 结束回合 · Q 暂停</span>
          <span class="num">{{ build }}</span>
        </div>
      </div>

      <div class="menu-right">
        <div class="menu-panel" v-if="panel === 'settings'">
          <div class="panel-title">设置</div>
          <settings-panel :store="store" />
        </div>

        <div class="menu-panel" v-else-if="panel === 'help'">
          <div class="panel-title">状态</div>
          <ul class="keyword-list">
            <li v-for="item in keywords" :key="item.key"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
          </ul>
          <div class="panel-title" style="margin-top: 14px">机制</div>
          <ul class="keyword-list">
            <li v-for="item in mechanics" :key="item.name"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
          </ul>
        </div>
      </div>
    </div>

    <p class="menu-error error" v-if="error || store.state.error">{{ error || store.state.error }}</p>
  </div>
  `,
};
