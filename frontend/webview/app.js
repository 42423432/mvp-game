// Entry: the only place that knows both the ViewModel and the screens.
// markRaw keeps the store out of Vue's reactive() wrapping — otherwise the computed refs
// inside it would be auto-unwrapped and the templates would read .value on plain values.
import { createStore } from "./store.js";
import { input, intentFromKey } from "./input.js";
import { CombatView } from "./views/combat.js";
import { ChoicesView } from "./views/choices.js";
import { MenuView } from "./views/menu.js";
import { GameoverView } from "./views/gameover.js";
import { PauseView } from "./views/pause.js";
import { BossIntro, FloorVeil, ReshuffleVeil, TurnBanner } from "./views/chrome.js";
import * as audio from "./audio.js";
import { watchOtherTabs } from "./session.js";

const { createApp, markRaw } = Vue;

const store = createStore();

// A screen the web view has no component for must never leave the player on a spinner.
const UnknownView = {
  props: ["store"],
  methods: {
    continueRun() {
      const choices = (this.store.state.view || {}).choices || [];
      if (choices.length) this.store.handleIntent(input.chooseOption(choices[0].index));
    },
  },
  template: `
  <div class="stage center-fallback">
    <div class="fallback">
      <h2>这一屏还没有 Web 版</h2>
      <p>后端返回的界面是 <code>{{ (store.state.view || {}).screen }}</code>。</p>
      <button class="ghost-btn" type="button" v-if="(store.state.view || {}).choices && store.state.view.choices.length"
              @click="continueRun">
        继续
      </button>
      <button class="ghost-btn" type="button" @click="store.toMenu()">回菜单</button>
    </div>
  </div>
  `,
};

createApp({
  components: {
    CombatView, ChoicesView, MenuView, GameoverView, PauseView, UnknownView,
    FloorVeil, BossIntro, TurnBanner, ReshuffleVeil,
  },
  data() {
    return { store: markRaw(store) };
  },
  computed: {
    screen() {
      return store.screen.value;
    },
    hasChoices() {
      return store.choices.value.length > 0;
    },
    bootError() {
      return store.state.error;
    },
    pauseOpen() {
      return store.state.pauseOpen;
    },
  },
  watch: {
    pauseOpen(open) {
      // Keep Tab and Enter out of the screen behind the pause overlay.
      const stage = document.querySelector(".stage");
      if (!stage) return;
      if (open) stage.setAttribute("inert", "");
      else stage.removeAttribute("inert");
    },
  },
  mounted() {
    // Browsers only allow audio after a user gesture: the first click or key turns it on.
    const unlockAudio = () => audio.unlock();
    window.addEventListener("pointerdown", unlockAudio, { passive: true });
    window.addEventListener("keydown", unlockAudio);
    // A second tab driving the same session is a real (and confusing) failure mode; say so.
    watchOtherTabs(() => store.markOtherTab());

    window.addEventListener("keydown", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      // Sliders and fields own their arrow/typing keys; Escape still closes an overlay.
      const tag = String((event.target && event.target.tagName) || "").toLowerCase();
      const inFormField = tag === "input" || tag === "textarea" || tag === "select";
      if (inFormField && event.key !== "Escape") return;
      const view = {
        screen: store.screen.value,
        hand: store.hand.value,
        choices: store.choices.value,
      };
      const intent = intentFromKey(event.key, view);
      if (!intent) return;
      event.preventDefault();
      store.handleIntent(intent);
    });
  },
  template: `
  <menu-view v-if="screen === 'menu'" :store="store" />
  <combat-view v-else-if="screen === 'combat'" :store="store" />
  <gameover-view v-else-if="screen === 'victory' || screen === 'defeat'" :store="store" />
  <choices-view v-else-if="hasChoices" :store="store" />
  <unknown-view v-else-if="screen !== 'boot'" :store="store" />
  <div class="stage center-fallback" v-else>
    <div class="fallback">
      <h2>正在连接 Python 后端…</h2>
      <p>如果一直停在这里，请确认 <code>python -m frontend.web_gui</code> 正在运行。</p>
      <p class="error" v-if="bootError">{{ bootError }}</p>
    </div>
  </div>

  <floor-veil :store="store" />
  <boss-intro :store="store" />
  <turn-banner :store="store" />
  <reshuffle-veil :store="store" />
  <div class="banner" v-if="store.state.banner">{{ store.state.banner }}</div>

  <pause-view v-if="store.state.pauseOpen" :store="store" />
  <p class="other-tab" v-if="store.state.otherTab" @click="store.clearOtherTab()">
    另一个标签页也在游玩这一局，建议只保留一个（点此关闭提示）
  </p>
  `,
}).mount("#app");
