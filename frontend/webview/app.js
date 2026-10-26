// Entry: decides which View is mounted. The only place that knows both the ViewModel and the screens.
// markRaw keeps the store out of Vue reactive() wrapping — otherwise every computed ref inside it
// would be auto-unwrapped and the templates would read `.value` on a plain value.
import { createStore } from "./store.js";
import { CombatView } from "./views/combat.js";
import { ChoicesView } from "./views/choices.js";

const { createApp, markRaw } = Vue;

const store = createStore();

createApp({
  components: { CombatView, ChoicesView },
  data() {
    return { store: markRaw(store) };
  },
  computed: {
    screen() { return store.screen.value; },
    bootError() { return store.state.error; },
    hasChoices() { return store.choices.value.length > 0; },
  },
  mounted() {
    store.boot("classic", 21);
    window.addEventListener("keydown", (event) => {
      if (event.key === "e" || event.key === "E") store.endTurn();
    });
  },
  template: `
  <combat-view v-if="screen === 'combat'" :store="store" />
  <choices-view v-else-if="hasChoices" :store="store" />
  <div class="center" v-else-if="bootError">
    <h1>连接失败</h1>
    <p class="error">{{ bootError }}</p>
    <p>先运行 python -m frontend.web_gui，再从它打印的地址打开页面。</p>
  </div>
  <div class="center" v-else>
    <h1>Card Depths</h1>
    <p>正在连接 Python 后端…</p>
  </div>
  `,
}).mount("#app");
