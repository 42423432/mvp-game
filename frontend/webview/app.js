// Entry: decides which View is mounted. This is the only place that knows both the
// ViewModel (store) and the concrete screens.
import { createStore } from "./store.js";
import { CombatView } from "./views/combat.js";

const { createApp } = Vue;

const store = createStore();
export { store };

createApp({
  components: { CombatView },
  data() {
    return { store, mode: "classic" };
  },
  mounted() {
    store.boot(this.mode, 21);
    window.addEventListener("keydown", (event) => {
      if (event.key === "e") store.endTurn();
    });
  },
  template: `
  <combat-view v-if="store.screen.value === 'combat'" :store="store" />
  <div class="center" v-else-if="store.state.error">
    <h1>启动失败</h1>
    <p class="error">{{ store.state.error }}</p>
    <p>先运行 <b>python -m frontend.web_gui</b>，再从它打印的地址打开页面。</p>
  </div>
  <div class="center" v-else>
    <h1>Card Depths</h1>
    <p>正在连接 Python 后端…</p>
  </div>
  `,
}).mount("#app");
