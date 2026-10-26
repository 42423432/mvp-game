// View: a generic options screen. Map nodes, card rewards, relic picks, shop rows and event
// options all arrive as the same `choices` array in the DTO — so one component covers them all.
export const ChoicesView = {
  props: ["store"],
  computed: {
    s() { return this.store.state; },
    view() { return this.store.state.view || {}; },
    session() { return this.store.session.value; },
    story() { return this.view.story || null; },
    choices() { return this.view.choices || []; },
    heading() {
      const screen = this.view.screen;
      return {
        map: "路线选择",
        reward: "选择一张牌",
        relic_reward: "选择一件遗物",
        shop: "商店",
        event: this.story ? this.story.name : "遭遇",
        campfire: "篝火",
        victory: "通关",
        defeat: "倒下",
      }[screen] || screen;
    },
  },
  methods: {
    pick(choice) {
      if (choice.enabled === false) return;
      this.store.chooseOption(choice.index);
    },
    hpRatio() { return this.session.hp / Math.max(1, this.session.max_hp); },
  },
  template: `
  <div class="stage">
    <header class="hud">
      <div>
        <div class="title">{{ heading }}</div>
        <div class="subtitle">{{ session.mode }} · 第 {{ session.floor }}/{{ session.floors_total }} 层 · 牌组 {{ session.deck_size }}</div>
      </div>
      <div class="spacer"></div>
      <div class="hp-block">
        <div class="hp-label"><span>生命</span><span>{{ session.hp }}/{{ session.max_hp }}</span></div>
        <div class="bar"><i :style="{ '--fill': (hpRatio() * 100) + '%' }"></i></div>
      </div>
      <div class="gold-chip">
        <img src="/assets/generated/icon_coin.png" alt="">
        <span>{{ session.gold }}</span>
      </div>
    </header>

    <main class="field" style="flex-direction: column; align-items: center; justify-content: center; gap: 26px;">
      <p class="story" v-if="story">{{ story.text }}</p>
      <div class="options">
        <button
          class="option"
          v-for="choice in choices"
          :key="choice.index"
          :disabled="choice.enabled === false"
          :class="{ disabled: choice.enabled === false }"
          @click="pick(choice)"
        >
          <span class="option-label">{{ choice.label }}</span>
          <span class="option-detail" v-if="choice.detail">{{ choice.detail }}</span>
        </button>
      </div>
      <div class="error" v-if="s.error">{{ s.error }}</div>
    </main>

    <footer class="hand-area" style="grid-template-columns: 1fr; justify-items: center;">
      <div class="hint">点击选项继续</div>
    </footer>
  </div>
  `,
};
