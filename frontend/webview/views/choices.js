// Generic options screen: map nodes, rewards, relic picks, shop rows, campfire, events,
// treasure and the 结算 restart option all arrive as the same `choices` array.
import { input } from "../input.js";
import { LogRibbon } from "./log.js";
import { DeckPanel } from "./deck.js";

const HEADINGS = {
  map: "路线选择",
  reward: "选择一张牌",
  relic_reward: "选择一件遗物",
  shop: "商店",
  campfire: "篝火",
  treasure: "宝藏",
  outcome: "结算",
};

export const ChoicesView = {
  props: ["store"],
  components: { LogRibbon, DeckPanel },
  computed: {
    session() {
      return this.store.session.value;
    },
    view() {
      return this.store.state.view || {};
    },
    story() {
      return this.store.story.value;
    },
    choices() {
      return this.store.choices.value;
    },
    heading() {
      if (this.story) return this.story.name;
      return HEADINGS[this.view.screen] || this.view.screen || "";
    },
    hpPercent() {
      return Math.max(0, Math.min(1, this.session.hp / Math.max(1, this.session.max_hp))) * 100;
    },
    floors() {
      const total = Number(this.session.floors_total) || 0;
      return Array.from({ length: total }, (_, index) => index + 1);
    },
    isMap() {
      return this.view.screen === "map";
    },
  },
  methods: {
    pick(choice) {
      if (choice.enabled === false) return;
      this.store.handleIntent(input.chooseOption(choice.index));
    },
    cardBody(choice) {
      return this.store.assetUrl("card_body_" + choice.card.kind);
    },
  },
  template: `
  <div class="stage choice-stage" :class="{ 'is-busy': store.state.busy }">
    <div class="bg-vignette" aria-hidden="true"></div>
    <div class="bg-dust" aria-hidden="true"></div>
    <div class="bg-runes" aria-hidden="true"></div>

    <header class="hud">
      <div class="hud-left">
        <div class="title">{{ heading }}</div>
        <div class="subtitle">
          {{ session.mode }} · 第 {{ session.floor }}/{{ session.floors_total }} 层 · 牌组 {{ session.deck_size }}
        </div>
      </div>

      <div class="hud-hp">
        <div class="hp-label"><span>生命</span><span class="num">{{ session.hp }}/{{ session.max_hp }}</span></div>
        <div class="bar"><i :style="{ '--fill': hpPercent + '%' }"></i><span class="ticks" aria-hidden="true"></span></div>
      </div>

      <div class="hud-right">
        <div class="gold-chip">
          <img :src="store.assetUrl('icon_coin')" alt="">
          <span class="num">{{ session.gold }}</span>
        </div>
        <div class="relic-row">
          <span class="relic" v-for="relic in session.relics" :key="relic.id" :title="relic.desc">{{ relic.name }}</span>
        </div>
        <deck-panel :store="store" />
      </div>
    </header>

    <main class="field center">
      <p class="story" v-if="story">{{ story.text }}</p>

      <div class="route" v-if="isMap" aria-hidden="true">
        <span
          class="route-node"
          v-for="n in floors"
          :key="n"
          :class="{ done: n < session.floor, current: n === session.floor, boss: n === session.floors_total }"
        >{{ n }}</span>
      </div>

      <div class="options">
        <button
          class="option"
          type="button"
          v-for="choice in choices"
          :key="choice.index"
          :disabled="choice.enabled === false"
          :class="[{ disabled: choice.enabled === false }, 'choice-' + choice.kind]"
          @click="pick(choice)"
        >
          <span class="option-card" v-if="choice.card" :style="{ backgroundImage: 'url(' + cardBody(choice) + ')' }"></span>
          <span class="option-body">
            <span class="option-label">{{ choice.label }}</span>
            <span class="option-detail" v-if="choice.detail">{{ choice.detail }}</span>
            <span class="option-flavor" v-if="choice.card && choice.card.flavor">{{ choice.card.flavor }}</span>
          </span>
          <span class="option-index num" v-if="choice.index < 9">{{ choice.index + 1 }}</span>
        </button>
      </div>

      <div class="error" v-if="store.state.error">{{ store.state.error }}</div>
      <log-ribbon :store="store" :limit="3" />
    </main>
  </div>
  `,
};
