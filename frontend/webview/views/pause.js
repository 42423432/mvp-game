// Pause overlay: the run keeps living on the server, this only stops the UI.
// 继续 / 设置 / 帮助 / 放弃本局（二次确认）。Q and Esc open and close it (see input.js).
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
        <button class="btn primary" type="button" @click="close">继续游戏</button>
        <button class="btn" type="button" @click="open('settings')">设置</button>
        <button class="btn" type="button" @click="open('help')">帮助</button>
        <button class="btn danger" type="button" @click="quit">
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
            1-9 出牌 / 选择选项 · E 结束回合 · T 切换目标 · Y 确认 · C 取消 · Q 或 Esc 暂停
          </p>
        </template>
      </div>
    </div>
  </div>
  `,
};
