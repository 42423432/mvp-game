// 暂停：屏风合拢。牌局仍在服务端活着，这里只停住界面。
// 继续 / 设置 / 帮助 / 放弃本局（二次确认）。Q 与 Esc 开关（见 input.js）。
import { SettingsPanel } from "./settings_panel.js";
import { KEYWORDS, MECHANICS } from "../keywords.js";

export const PauseView = {
  props: ["store"],
  components: { SettingsPanel },
  data() {
    return { tab: "menu", confirmQuit: false };
  },
  mounted() {
    // In a sub-tab Escape goes back one level; on the main tab the global handler closes it.
    this.onKey = (event) => {
      if (event.key !== "Escape" || this.tab === "menu") return;
      event.stopPropagation();
      event.preventDefault();
      this.back();
    };
    window.addEventListener("keydown", this.onKey, true);
    const first = this.$el.querySelector("button, input");
    if (first && typeof first.focus === "function") first.focus();
  },
  beforeUnmount() {
    window.removeEventListener("keydown", this.onKey, true);
  },
  computed: {
    keywords() {
      return KEYWORDS;
    },
    mechanics() {
      return MECHANICS;
    },
  },
  methods: {
    close() {
      this.store.closePause();
    },
    open(tab) {
      this.tab = tab;
      this.confirmQuit = false;
    },
    back() {
      this.tab = "menu";
      this.confirmQuit = false;
    },
    quit() {
      // Two clicks: leaving a run is the one action here that cannot be undone.
      if (!this.confirmQuit) {
        this.confirmQuit = true;
        return;
      }
      this.store.abandon();
    },
  },
  template: `
  <div class="overlay" role="dialog" aria-modal="true" aria-label="暂停">
    <div class="overlay-card">
      <header class="overlay-head">
        <h2>暂停</h2>
        <button class="ghost-btn" type="button" @click="close">继续游戏 [Esc]</button>
      </header>

      <div class="overlay-body" v-if="tab === 'menu'">
        <button class="seal-btn" type="button" @click="close">继续游戏</button>
        <button class="ghost-btn" type="button" @click="open('settings')">设置</button>
        <button class="ghost-btn" type="button" @click="open('help')">帮助</button>
        <button class="ghost-btn danger" type="button" @click="quit">
          {{ confirmQuit ? "确定放弃本局？再点一次" : "放弃本局" }}
        </button>
        <p class="overlay-note">本局进度已自动保存在服务端，回菜单后可以用「继续」回来。</p>
      </div>

      <div class="overlay-body" v-else>
        <button class="ghost-btn" type="button" @click="back">返回</button>

        <settings-panel v-if="tab === 'settings'" :store="store" />

        <template v-else>
          <h3 class="overlay-sub">状态</h3>
          <ul class="keyword-list">
            <li v-for="item in keywords" :key="item.key"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
          </ul>
          <h3 class="overlay-sub">机制</h3>
          <ul class="keyword-list">
            <li v-for="item in mechanics" :key="item.name"><b>{{ item.name }}</b><span>{{ item.text }}</span></li>
          </ul>
          <h3 class="overlay-sub">按键</h3>
          <p class="overlay-note">
            Tab / Shift+Tab 切换区域 · 方向键选择 · 1–9 选中手牌或选项 · Enter 确认 ·
            T / Shift+T 换目标 · E 请求结束回合 · P 药水 · B 牌组 · H 操作帮助 · Esc 取消/返回
          </p>
        </template>
      </div>
    </div>
  </div>
  `,
};
