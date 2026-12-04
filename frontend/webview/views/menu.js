// 标题屏：竖排题名 + 朱印，三卷玩法，继续半卷，右侧设置/帮助。
import { api } from "../api.js";
import { SettingsPanel } from "./settings_panel.js";
import { StageBackdrop } from "./chrome.js";
import { KEYWORDS, MECHANICS } from "../keywords.js";
import { bonusForLevel, levelInfo } from "../profile.js";
import {PLAYER_PORTRAIT} from '../portraits.js';
import {PortraitImage} from '../components/portrait-image.js';

// Bump when the bundle changes: the title screen prints it, so "am I looking at the new
// build?" is answerable at a glance instead of being guessed (a stale browser bundle once
// looked exactly like "the redesign changed nothing").
const BUILD = "ink-v8-lantern-art";

const MODES = [
  { id: "classic", name: "经典", desc: "5 层地图，打完 Boss 即通关" },
  { id: "daily", name: "日挑战", desc: "每天一局，种子由后端决定" },
  { id: "endless", name: "无尽", desc: "没有终点，只有更深的层数" },
];

const TITLE_CHARS = ["卡", "牌", "深", "渊"];

export const MenuView = {
  props: ["store"],
  components: { SettingsPanel, StageBackdrop, PortraitImage },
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
    portrait() {return PLAYER_PORTRAIT;},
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
    this.closed=false;
    this.healthController=new AbortController();
    this.onPanelKey = (event) => {
      if (event.key !== 'Escape' || !this.panel) return;
      event.stopPropagation();
      event.preventDefault();
      this.panel = '';
      this.$nextTick(() => this.panelReturnFocus?.focus());
    };
    window.addEventListener('keydown', this.onPanelKey, true);
    try {
      const health = await api.health({signal:this.healthController.signal});
      if(this.closed)return;
      this.available = health.modes || null;
    } catch (err) {
      if(!this.closed)this.error = err.message;
    }
  },
  beforeUnmount() {
    this.closed=true;this.healthController?.abort();
    window.removeEventListener('keydown', this.onPanelKey, true);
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
      if (this.panel !== name) this.panelReturnFocus = document.activeElement;
      this.panel = this.panel === name ? "" : name;
    },
  },
  template: `
  <div class="stage menu-stage">
    <stage-backdrop />
    <div class="menu-body">
      <section class="menu-left">
        <div class="brand"><p class="section-kicker">一人 · 一副牌 · 万丈深渊</p>
          <h1 class="brand-title"><span class="brand-chars"><span v-for="char in titleChars" :key="char">{{ char }}</span></span><span class="brand-seal">渊</span></h1>
          <p class="brand-en">Card Depths</p><p class="brand-sub">以手中之牌，抵达深渊尽头。</p>
        </div>
        <div class="menu-portrait" aria-hidden="true"><div class="menu-enso"></div><portrait-image :src="portrait.src" :fallback="portrait.fallback" :alt="portrait.name" /></div>
        <div class="menu-prologue"><span>回合制卡牌 Roguelike</span><p>选择路线，收集卡牌。<br>每一次下潜，写下不同的结局。</p></div>
      </section>
      <section class="menu-center" aria-label="开始旅程">
        <div class="menu-section-title"><span class="section-kicker">启程</span><h2>选择你的下潜</h2></div>
        <button class="continue-scroll continue-card" v-if="pointer" :disabled="busy" @click="resume"><span class="continue-title">继续上一局</span><span class="continue-info">{{ continueInfo }}</span></button>
        <div class="modes" data-input-group="menu">
          <button class="mode-scroll mode-card" type="button" v-for="(mode,index) in modes" :key="mode.id" :data-game-mode="mode.id"
            :class="{disabled:!enabled(mode)}" :disabled="!enabled(mode)||busy" @click="pick(mode)">
            <span class="mode-number num">0{{ index+1 }}</span><span class="mode-copy"><span class="mode-name">{{ mode.name }}</span><span class="mode-desc">{{ mode.desc }}</span></span><span class="mode-arrow" aria-hidden="true">↗</span>
          </button>
        </div>
        <div class="menu-links"><button class="ghost-btn" @click="togglePanel('settings')">设置</button><button class="ghost-btn" @click="togglePanel('help')">帮助</button></div>
        <div class="menu-foot"><span>方向键选择 · Enter启程</span><span class="num">{{ build }}</span></div>
      </section>
      <aside class="menu-right">
        <div class="menu-panel" v-if="panel === 'settings'"><div class="panel-title">设置</div><button class="ghost-btn" @click="togglePanel('settings')">关闭 [Esc]</button><settings-panel :store="store" /></div>
        <div class="menu-panel" v-else-if="panel === 'help'"><button class="ghost-btn" @click="togglePanel('help')">关闭 [Esc]</button><div class="panel-title">行前须知</div>
          <ul class="keyword-list"><li v-for="item in keywords" :key="item.key"><b>{{ item.name }}</b><span>{{ item.text }}</span></li></ul>
          <div class="panel-title">机制</div><ul class="keyword-list"><li v-for="item in mechanics" :key="item.name"><b>{{ item.name }}</b><span>{{ item.text }}</span></li></ul>
        </div>
        <div class="menu-journal" v-else>
          <span class="section-kicker">行者手记</span><div class="profile-card"><div class="profile-head"><span class="profile-level">Lv.{{ levelInfo.level }}</span><span class="profile-xp num">{{ levelInfo.xp }} / {{ levelInfo.need }}</span></div>
            <div class="profile-bar"><i :style="{width:levelPercent+'%'}"></i></div><p class="profile-bonus">本局加成：生命 +{{ bonus.hp }} · 金币 +{{ bonus.gold }}</p><p class="profile-meta">{{ profile.runs }} 局 · {{ profile.wins }} 胜 · 最深层 {{ profile.bestFloor }}</p></div>
          <div class="menu-controls-note"><span class="section-kicker">随心而行</span><p>鼠标直接出牌<br>键盘精确选择<br>手势遥控整场旅程</p><span>从顶部开启手势模式，张掌片刻即可开始。</span></div>
        </div>
      </aside>
    </div><p class="menu-error error" v-if="error || store.state.error" role="alert">{{ error || store.state.error }}</p>
  </div>`,
};
